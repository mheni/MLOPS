"""Continuous deployment step, run by GitHub Actions on the self-hosted runner (your PC).

It deploys the images published by CI on ghcr.io (tag = commit), tests the result
INSIDE the cluster, and ROLLS BACK automatically if something fails.

Usage:
    python scripts/cd_deploy.py --registry ghcr.io/<owner> --tag sha-abc1234

Environment variables (GitHub Actions secrets):
    POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB   database of the application
    GHCR_USER, GHCR_PULL_TOKEN                       (optional) to pull PRIVATE images
Written in Python (standard library only) so that it runs the same on Windows and Ubuntu.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMESPACE = "iris"
ALLOWED_CONTEXTS = {"docker-desktop", "minikube"}
DEPLOYMENTS = ["model-service", "backend", "frontend", "drift-monitor"]
IMAGES = ["iris-frontend", "iris-backend", "iris-model-service", "iris-drift-monitor"]
PULL_SECRET = "ghcr-pull"


def log(message):
    print(f"==> {message}", flush=True)


def kubectl(*args, check=True, input_text=None):
    """Run kubectl and return its standard output (raise on error if check=True)."""
    result = subprocess.run(["kubectl", *args], input=input_text, capture_output=True, text=True)
    if result.stdout.strip():
        print(result.stdout.rstrip(), flush=True)
    if result.returncode != 0:
        print(result.stderr.rstrip(), file=sys.stderr, flush=True)
        if check:
            raise RuntimeError(f"kubectl {' '.join(args)} failed")
    return result.stdout.strip()


def kubectl_quiet(*args):
    result = subprocess.run(["kubectl", *args], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""


def check_context():
    context = kubectl_quiet("config", "current-context")
    log(f"Kubernetes context: {context}")
    if context not in ALLOWED_CONTEXTS:
        raise RuntimeError(f"refusing to deploy to context '{context}' (allowed: {sorted(ALLOWED_CONTEXTS)})")


def write_secret_env():
    values = {key: os.environ.get(key, "") for key in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")}
    missing = [key for key, value in values.items() if not value]
    if missing:
        raise RuntimeError(f"missing GitHub secrets: {missing}")
    text = "".join(f"{key}={value}\n" for key, value in values.items())
    (ROOT / "k8s" / "secret.env").write_text(text, encoding="utf-8")


def create_pull_secret():
    """Return True if a pull secret for private ghcr.io images was created."""
    user, token = os.environ.get("GHCR_USER"), os.environ.get("GHCR_PULL_TOKEN")
    if not (user and token):
        log("No GHCR_PULL_TOKEN: images are pulled anonymously (public packages)")
        return False
    manifest = kubectl(
        "-n", NAMESPACE, "create", "secret", "docker-registry", PULL_SECRET,
        "--docker-server=ghcr.io", f"--docker-username={user}", f"--docker-password={token}",
        "--dry-run=client", "-o", "yaml",
    )
    kubectl("apply", "-f", "-", input_text=manifest)
    return True


def write_overlay(registry, tag, use_pull_secret):
    """Kustomize overlay: the base k8s/ folder + images from ghcr.io (+ pull secret)."""
    overlay = ROOT / "build" / "cd-overlay"
    overlay.mkdir(parents=True, exist_ok=True)
    lines = [
        "apiVersion: kustomize.config.k8s.io/v1beta1",
        "kind: Kustomization",
        "resources:",
        "  - ../../k8s",
        "images:",
    ]
    for image in IMAGES:
        lines += [f"  - name: {image}", f"    newName: {registry}/{image}", f"    newTag: {tag}"]
    if use_pull_secret:
        lines += [
            "patches:",
            "  - target:",
            "      kind: Deployment",
            "    patch: |-",
            "      - op: add",
            "        path: /spec/template/spec/imagePullSecrets",
            f"        value: [{{name: {PULL_SECRET}}}]",
        ]
    (overlay / "kustomization.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return overlay


def revisions():
    """Current revision number of each Deployment (to know which ones the apply changed)."""
    jsonpath = "{.metadata.annotations.deployment\\.kubernetes\\.io/revision}"
    return {name: kubectl_quiet("-n", NAMESPACE, "get", "deployment", name, "-o", f"jsonpath={jsonpath}")
            for name in DEPLOYMENTS}


def wait_rollouts(timeout="300s"):
    ok = True
    for name in DEPLOYMENTS:
        log(f"Waiting for deployment/{name}")
        result = subprocess.run(["kubectl", "-n", NAMESPACE, "rollout", "status", f"deployment/{name}",
                                 f"--timeout={timeout}"], capture_output=True, text=True)
        print((result.stdout + result.stderr).rstrip(), flush=True)
        ok = ok and result.returncode == 0
    return ok


def run_smoke_test(registry, tag, use_pull_secret):
    log("Smoke test inside the cluster (Job)")
    script = (ROOT / "tests" / "smoke_test.py").as_posix()
    configmap = kubectl("-n", NAMESPACE, "create", "configmap", "smoke-test-script",
                        f"--from-file={script}", "--dry-run=client", "-o", "yaml")
    kubectl("apply", "-f", "-", input_text=configmap)
    kubectl("-n", NAMESPACE, "delete", "job", "smoke-test", "--ignore-not-found")

    job = (ROOT / "k8s" / "extras" / "smoke-test-job.yaml").read_text(encoding="utf-8")
    job = job.replace("image: iris-backend:local", f"image: {registry}/iris-backend:{tag}")
    if use_pull_secret:
        job = job.replace("      restartPolicy: Never",
                          f"      restartPolicy: Never\n      imagePullSecrets:\n        - name: {PULL_SECRET}")
    kubectl("apply", "-f", "-", input_text=job)

    for _ in range(90):
        succeeded = kubectl_quiet("-n", NAMESPACE, "get", "job", "smoke-test", "-o", "jsonpath={.status.succeeded}")
        failed = kubectl_quiet("-n", NAMESPACE, "get", "job", "smoke-test", "-o", "jsonpath={.status.failed}")
        if succeeded == "1" or (failed and int(failed) >= 1):
            break
        time.sleep(2)
    kubectl("-n", NAMESPACE, "logs", "job/smoke-test", check=False)
    return succeeded == "1"


def rollback(changed):
    if not changed:
        log("Nothing to roll back")
        return
    for name in changed:
        log(f"ROLLBACK deployment/{name}")
        kubectl("-n", NAMESPACE, "rollout", "undo", f"deployment/{name}", check=False)
    wait_rollouts()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Deploy CI images to the local cluster")
    parser.add_argument("--registry", required=True, help="e.g. ghcr.io/my-github-login")
    parser.add_argument("--tag", required=True, help="e.g. sha-abc1234")
    args = parser.parse_args(argv)

    check_context()
    write_secret_env()
    kubectl("apply", "-f", str(ROOT / "k8s" / "00-namespace.yaml"))
    use_pull_secret = create_pull_secret()
    overlay = write_overlay(args.registry, args.tag, use_pull_secret)

    before = revisions()
    log(f"Deploying {args.registry}/<image>:{args.tag}")
    kubectl("apply", "-k", str(overlay))
    rollouts_ok = wait_rollouts()
    after = revisions()
    changed = [name for name in DEPLOYMENTS if before[name] and before[name] != after[name]]
    log(f"Deployments updated by this run: {changed or 'none'}")

    if not rollouts_ok:
        log("FAILED: the new pods did not become ready")
        rollback(changed)
        return 1
    if not run_smoke_test(args.registry, args.tag, use_pull_secret):
        log("FAILED: smoke test")
        rollback(changed)
        return 1

    log(f"SUCCESS: {args.tag} deployed and tested")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
