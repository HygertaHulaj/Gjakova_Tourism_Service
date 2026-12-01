# Development image: Vite dev server with hot reload. The production build is served by nginx:
# infrastructure/nginx/Dockerfile (docs/DEPLOYMENT.md).
FROM node:22-slim

WORKDIR /app
RUN chown node:node /app
USER node

COPY --chown=node:node package.json package-lock.json ./
RUN npm ci

COPY --chown=node:node . .

EXPOSE 5180
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
