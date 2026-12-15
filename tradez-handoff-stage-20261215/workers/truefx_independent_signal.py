#!/usr/bin/env python3
"""Independently evaluate frozen failed-break signal from TrueFX bar aggregates."""
from datetime import timedelta
def signal(bars,t):
 previous=[t-timedelta(minutes=15*j) for j in range(5,0,-1)];future=[t+timedelta(minutes=15*j) for j in range(5)]
 if any(x not in bars for x in previous+future):return 'MISSING_BARS'
 ceiling=max(bars[x]['high'] for x in previous[:4]);floor=min(bars[x]['low'] for x in previous[:4]);trigger=bars[previous[-1]];upper=trigger['high']>ceiling>trigger['close'];lower=trigger['low']<floor<trigger['close']
 return 'short' if upper and not lower else 'long' if lower and not upper else 'none'
