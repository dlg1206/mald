FROM node:22-alpine3.22 AS builder
ARG VITE_AIR_GAPPED=false
ENV VITE_AIR_GAPPED=${VITE_AIR_GAPPED}
WORKDIR /build
# install dependencies
COPY package*.json ./
RUN npm ci
# build app
COPY src src
COPY index.html vite.config.js /build/
RUN npm run build

# Stage 2: Serve app with Nginx
FROM nginx:1.29.1-alpine3.22 AS runtime
# copy vite build
RUN rm -rf /usr/share/nginx/html/*
COPY --from=builder /build/dist /usr/share/nginx/html
# copy nginx conf file
COPY nginx.conf /etc/nginx/conf.d/default.conf
# launch ngnix
ENTRYPOINT ["nginx", "-g", "daemon off;"]
