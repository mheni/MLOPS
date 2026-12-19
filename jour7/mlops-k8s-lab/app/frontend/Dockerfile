FROM nginx:1.27-alpine

# Only the static page is baked into the image.
# The nginx configuration (reverse proxy /api -> backend) is injected by
# Kubernetes from a ConfigMap (k8s/config/nginx.conf), so it can change
# without rebuilding the image.
COPY index.html /usr/share/nginx/html/index.html

EXPOSE 80
