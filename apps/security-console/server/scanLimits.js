export const SCAN_TIMEOUT_SECONDS = 120 * 60;
// Allow Runtime to export reports after its scan deadline.
export const AGENTCORE_TIMEOUT_MS = (SCAN_TIMEOUT_SECONDS + 300) * 1000;
export const SCAN_TIMEOUT_MESSAGE = '扫描达到 120 分钟时限';
