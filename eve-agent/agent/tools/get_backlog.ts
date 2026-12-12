import { defineTool } from 'eve/tools';
import { z } from 'zod';
import { localGet } from '../lib/api';
export default defineTool({
  description: 'Read shareable backlog verdicts, focus, warnings and exact highlights. Private recordings are excluded.',
  inputSchema: z.object({}),
  async execute() {
    const data = await localGet('/api/agent/backlog');
    return { ...data, recordings: data.recordings.map(({ segments, ...record }: { segments: unknown; [key: string]: unknown }) => record) };
  },
});
