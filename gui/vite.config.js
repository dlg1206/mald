import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => ({
    plugins: [react()],
    // configure to point to localhost if not prod
    server: {
        proxy: mode !== 'production' ? {
            '/scan': 'http://localhost:4000',
            // '/inject': 'http://localhost:4000',
        } : undefined,
    },
}))
