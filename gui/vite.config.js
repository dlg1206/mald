import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ command, mode }) => {
    const isProduction = mode === 'production';
    const disableProxy = process.env.VITE_DISABLE_PROXY === 'true';

    return {
        plugins: [react()],
        server: {
            proxy: !isProduction && !disableProxy
                ? {
                    '/scan': 'http://localhost:4000',
                    '/inject': 'http://localhost:4000',
                }
                : undefined,
        },
    };
});
