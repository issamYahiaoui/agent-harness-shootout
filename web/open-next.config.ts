// OpenNext adapter config for Cloudflare Workers.
// Every page fetches live data per request, so no incremental cache (and no R2 bucket) is needed.
import { defineCloudflareConfig } from "@opennextjs/cloudflare";

export default defineCloudflareConfig({});
