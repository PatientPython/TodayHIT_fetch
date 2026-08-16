/**
 * @file 今日哈工大邮件预览命令。
 */

import { execFile } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { cli, Strategy } from '../dist/src/registry-api.js';
import { CliError } from '../dist/src/errors.js';

/** @brief execFile 的 Promise 版本，便于调用 Python 邮件生成脚本。 */
const execFileAsync = promisify(execFile);

/**
 * @brief 获取邮件生成脚本绝对路径。
 * @return {string} Python 邮件生成脚本路径。
 */
function getMailScriptPath() {
  /** @brief 当前模块文件绝对路径。 */
  const currentFilePath = fileURLToPath(import.meta.url);
  /** @brief 当前模块所在目录。 */
  const currentDirPath = dirname(currentFilePath);
  return resolve(currentDirPath, 'scripts', 'today_hit_email.py');
}

cli({
  site: 'today-hit',
  name: 'mail-preview',
  access: 'read',
  description: '生成今日哈工大邮件主题与正文预览',
  strategy: Strategy.LOCAL,
  browser: false,
  defaultFormat: 'yaml',
  args: [
    { name: 'start', type: 'string', required: false, help: '北京时间开始时间，格式：YYYY-MM-DD HH:MM' },
    { name: 'end', type: 'string', required: false, help: '北京时间结束时间，格式：YYYY-MM-DD HH:MM' },
    { name: 'limit', type: 'int', required: false, help: '最多返回多少条，默认不过滤' },
  ],
  columns: ['subject', 'body', 'count'],
  /**
   * @brief 生成邮件预览结果。
   * @param {Record<string, any>} kwargs OpenCLI 参数对象。
   * @return {Promise<Array<Record<string, any>>>} 邮件预览行。
   */
  func: async (kwargs) => {
    /** @brief Python 邮件脚本路径。 */
    const scriptPath = getMailScriptPath();
    /** @brief 传给 Python 脚本的参数列表。 */
    const scriptArgs = ['--json'];
    if (kwargs.start) scriptArgs.push('--start', String(kwargs.start));
    if (kwargs.end) scriptArgs.push('--end', String(kwargs.end));
    if (kwargs.limit !== undefined) scriptArgs.push('--limit', String(kwargs.limit));
    try {
      /** @brief Python 脚本执行结果。 */
      const result = await execFileAsync('python3', [scriptPath, ...scriptArgs], {
        maxBuffer: 8 * 1024 * 1024,
      });
      /** @brief Python 返回的 JSON 文本。 */
      const stdoutText = result.stdout.trim();
      /** @brief 反序列化后的邮件预览载荷。 */
      const payload = JSON.parse(stdoutText);
      return [{
        subject: String(payload.subject ?? ''),
        body: String(payload.body ?? ''),
        count: Number(payload.count ?? 0),
      }];
    } catch (error) {
      /** @brief 归一化后的错误信息文本。 */
      const messageText = error instanceof Error ? error.message : String(error);
      throw new CliError('COMMAND_EXECUTION_FAILED', `today-hit mail-preview 生成失败：${messageText}`);
    }
  },
});
