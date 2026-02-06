import { test as base } from '@playwright/test';
import type { PlayWrightAiFixtureType } from '@midscene/web/playwright';
import { PlaywrightAiFixture } from '@midscene/web/playwright';
import 'dotenv/config';
// 实现对环境变量的读取

// export const test = base.extend<PlayWrightAiFixtureType>(PlaywrightAiFixture());

type ReportFixture = {
  recordToReport: (name: string, data: unknown) => Promise<void>;
};

export const test = base.extend<PlayWrightAiFixtureType & ReportFixture>({
  ...PlaywrightAiFixture(),
  recordToReport: async ({}, use, testInfo) => {
    await use(async (name, data) => {
      const body = Buffer.from(JSON.stringify(data ?? {}, null, 2));
      await testInfo.attach(name, {
        body,
        contentType: 'application/json',
      });
    });
  },
});
