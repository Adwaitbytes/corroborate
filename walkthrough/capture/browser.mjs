// Shared browser launcher: the cached Chrome for Testing build, headless, so recordings never take the user's screen.
import { chromium } from 'playwright-core';
import { homedir } from 'node:os';

export const CHROME = `${homedir()}/Library/Caches/ms-playwright/chromium-1255/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing`;

export function launch() {
  return chromium.launch({ executablePath: CHROME, headless: true, args: ['--window-size=1920,1080'] });
}
