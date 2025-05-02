FROM node:18
# accept request from any address
ENV HOST=0.0.0.0

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .

EXPOSE 3000

CMD ["npm", "start"]

