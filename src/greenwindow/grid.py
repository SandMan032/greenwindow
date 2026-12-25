"""Grid calculations shared by every part of GreenWindow."""


def net_demand(demand, solar, wind):
    """Demand left for other power plants after solar and wind."""
    return demand - solar - wind


def worker_limit(net, quiet, busy, max_workers=20):
    """How many workers may run, from 0 to max_workers. Busier means fewer."""
    share = (busy - net) / (busy - quiet)
    share = max(0, min(1, share))
    return round(share * max_workers)
