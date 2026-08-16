/**
 * @file 今日哈工大公告公示命令。
 */

import { cli, Strategy } from '../dist/src/registry-api.js';
import { runFetcher } from './shared.js';

cli({
  site: 'today-hit',
  name: 'notices',
  access: 'read',
  description: '抓取今日哈工大-公告公示栏目',
  strategy: Strategy.LOCAL,
  browser: false,
  defaultFormat: 'yaml',
  args: [
    { name: 'start', type: 'string', required: false, help: '北京时间开始时间，格式：YYYY-MM-DD HH:MM' },
    { name: 'end', type: 'string', required: false, help: '北京时间结束时间，格式：YYYY-MM-DD HH:MM' },
    { name: 'limit', type: 'int', required: false, help: '最多返回多少条，默认不过滤' },
  ],
  columns: ['source', 'publishedAt', 'title', 'intro', 'url'],
  /**
   * @brief 执行公告公示抓取。
   * @param {Record<string, any>} kwargs OpenCLI 参数。
   * @return {Promise<Array<Record<string, any>>>} 结果列表。
   */
  func: async (kwargs) => runFetcher('notices', kwargs),
});
