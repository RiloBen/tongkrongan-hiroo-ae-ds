// Mount only behind the existing owner authentication/authorization middleware.
import { Router } from 'express';
export function analyticsRouter(requireOwner) {
  const router = Router();
  router.use(requireOwner);
  for (const path of ['dashboard', 'daily-report', 'menu-daily']) {
    router.get('/'+path, async (req,res) => {
      try {
        const url = new URL('/analytics/'+path, process.env.DS_API_URL);
        const keys = path === 'daily-report' ? ['business_date'] : ['start_date','end_date'];
        for (const key of keys) {
          if (typeof req.query[key] !== 'string') return res.status(400).json({error:'Missing '+key});
          url.searchParams.set(key,req.query[key]);
        }
        const response = await fetch(url,{headers:{'x-service-key':process.env.DS_API_KEY},signal:AbortSignal.timeout(10000)});
        if (!response.ok) return res.status(response.status === 422 ? 422 : 502).json({error:'Analytics unavailable'});
        return res.json(await response.json());
      } catch { return res.status(503).json({error:'Analytics unavailable'}); }
    });
  }
  return router;
}
// app.use('/api/analytics', analyticsRouter(requireOwner));
