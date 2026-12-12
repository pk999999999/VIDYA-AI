import { defineTool } from 'eve/tools';
import { z } from 'zod';
import { localGet } from '../lib/api';
export default defineTool({
  description: 'Retrieve exact timestamped excerpts matching a query. Keyword search only; private recordings excluded.',
  inputSchema: z.object({ query: z.string().min(1).max(1000) }),
  async execute({ query }) { return localGet(`/api/search?public_only=true&q=${encodeURIComponent(query)}`); },
});
