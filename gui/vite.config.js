import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({mode}) => {
    const isProduction = mode === 'production';
    const disableProxy = process.env.VITE_DISABLE_PROXY === 'true';

    return {
        plugins: [react()],
        server: {
            proxy: !isProduction && !disableProxy
                ? {
                    '/api': {
                        target: 'http://localhost:4000',
                        changeOrigin: true,
                    },
                }
                : undefined,
        },
    };
});
