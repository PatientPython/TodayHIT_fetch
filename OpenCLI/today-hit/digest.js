/**
 * @file 今日哈工大三栏目汇总命令。
 */

import { cli, Strategy } from '../dist/src/registry-api.js';
import { runFetcher } from './shared.js';

cli({
  site: 'today-hit',
  name: 'digest',
  access: 'read',
  description: '按优先级汇总公告公示、新闻快讯、创新创业三个栏目',
  strategy: Strategy.LOCAL,
  browser: false,
  defaultFormat: 'yaml',
  args: [
    { name: 'start', type: 'string', required: false, help: '北京时间开始时间，格式：YYYY-MM-DD HH:MM' },
    { name: 'end', type: 'string', required: false, help: '北京时间结束时间，格式：YYYY-MM-DD HH:MM' },
    { name: 'limit', type: 'int', required: false, help: '最多返回多少条，默认不过滤' },
  ],
  columns: ['group', 'source', 'publishedAt', 'title', 'intro', 'url'],
  /**
   * @brief 执行三栏目合并抓取。
   * @param {Record<string, any>} kwargs OpenCLI 参数。
   * @return {Promise<Array<Record<string, any>>>} 结果列表。
   */
  func: async (kwargs) => runFetcher('digest', kwargs),
});
