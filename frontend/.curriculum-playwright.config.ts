import {defineConfig} from '@playwright/test'
import {mkdtempSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
const testData=mkdtempSync(join(tmpdir(),'chessbuilder-curriculum-e2e-'))
export default defineConfig({testDir:'./e2e',testMatch:'coach-curriculum.pw.ts',workers:1,use:{baseURL:'http://127.0.0.1:5181',browserName:'chromium'},webServer:[{command:'python -m uvicorn chessbuilder.main:app --host 127.0.0.1 --port 8011',url:'http://127.0.0.1:8011/api/health',env:{CHESSBUILDER_AUTO_HISTORY:'0',CHESSBUILDER_DATA_DIR:testData}},{command:'npm run dev -- --config .curriculum-vite.config.ts',url:'http://127.0.0.1:5181'}]})
