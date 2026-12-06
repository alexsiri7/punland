export interface ShardBucket {
  readonly specs: readonly string[];
  readonly shard?: string;
}
export const SHARDS: readonly ShardBucket[];
export const SHARD_COUNT: number;
export function shardArgs(shardIndex: number, specFiles: readonly string[]): string[];
export function discoverSpecs(): string[];
