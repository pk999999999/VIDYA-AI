import { defineTool } from 'eve/tools';
import { z } from 'zod';
import { localGet } from '../lib/api';
export default defineTool({
  description: 'Create a clip plan within a strict time budget using saved focus. Private recordings excluded. Does not render video.',
  inputSchema: z.object({ minutes: z.number().int().min(1).max(60).default(5) }),
  async execute({ minutes }) { return localGet(`/api/plan?public_only=true&minutes=${minutes}`); },
});
