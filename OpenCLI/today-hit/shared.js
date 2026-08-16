/**
 * @file today-hit 插件共享工具。
 */

import { execFile } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { CliError } from '../dist/src/errors.js';

/** @brief execFile 的 Promise 版本，便于异步调用 Python 抓取脚本。 */
const execFileAsync = promisify(execFile);

/**
 * @brief 返回当前插件目录下抓取脚本的绝对路径。
 * @return {string} Python 抓取脚本路径。
 */
export function getFetcherScriptPath() {
  /** @brief 当前模块文件路径。 */
  const currentFilePath = fileURLToPath(import.meta.url);
  /** @brief 当前模块所在目录。 */
  const currentDirPath = dirname(currentFilePath);
  return resolve(currentDirPath, 'scripts', 'today_hit_fetch.py');
}

/**
 * @brief 将 OpenCLI 命令参数转换为抓取脚本参数。
 * @param {string} commandName 抓取子命令名。
 * @param {Record<string, any>} kwargs OpenCLI 解析后的参数。
 * @return {string[]} 传给 Python 的命令行参数数组。
 */
export function buildFetcherArgs(commandName, kwargs) {
  /** @brief Python 子命令参数。 */
  const fetcherArgs = [commandName, '--json'];
  if (kwargs.start) fetcherArgs.push('--start', String(kwargs.start));
  if (kwargs.end) fetcherArgs.push('--end', String(kwargs.end));
  if (kwargs.limit !== undefined) fetcherArgs.push('--limit', String(kwargs.limit));
  return fetcherArgs;
}

/**
 * @brief 调用 Python 抓取脚本并解析 JSON 结果。
 * @param {string} commandName 抓取子命令名。
 * @param {Record<string, any>} kwargs OpenCLI 解析后的参数。
 * @return {Promise<Array<Record<string, any>>>} 结构化结果列表。
 */
export async function runFetcher(commandName, kwargs) {
  /** @brief Python 抓取脚本路径。 */
  const scriptPath = getFetcherScriptPath();
  /** @brief 传给 Python 的参数。 */
  const fetcherArgs = buildFetcherArgs(commandName, kwargs);
  try {
    /** @brief Python 抓取脚本执行结果。 */
    const result = await execFileAsync('python3', [scriptPath, ...fetcherArgs], {
      maxBuffer: 8 * 1024 * 1024,
    });
    /** @brief Python 返回的 JSON 文本。 */
    const stdoutText = result.stdout.trim();
    /** @brief 反序列化后的抓取载荷。 */
    const payload = JSON.parse(stdoutText);
    return Array.isArray(payload.items) ? payload.items : [];
  } catch (error) {
    /** @brief 归一化后的错误信息文本。 */
    const messageText = error instanceof Error ? error.message : String(error);
    throw new CliError('COMMAND_EXECUTION_FAILED', `today-hit ${commandName} 抓取失败：${messageText}`);
  }
}
