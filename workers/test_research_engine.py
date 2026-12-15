import unittest
from datetime import datetime,timedelta,timezone
from research_engine import simulate

SPEC={'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2}
def bar(t,bo,bc,ao):
    return {'timestamp_utc':f'2024-01-02T{t}:00Z','bid_open':bo,'bid_close':bc,'ask_open':ao}

class ExecutionTests(unittest.TestCase):
    def test_short_target_and_time_exit_use_observed_ask(self):
        rows=[bar('07:45','1.0002','1.0000','1.0004'),bar('08:00','1.0000','1.0000','1.0002'),bar('08:15','0.9970','0.9970','0.9972'),bar('08:30','0.9970','0.9970','0.9972'),bar('08:45','0.9970','0.9970','0.9972'),bar('09:00','0.9970','0.9970','0.9972'),bar('09:15','0.9970','0.9970','0.9972')]
        trade=simulate(rows,{**SPEC,'max_hold_bars':4,'stop_pips':10,'target_pips':20})[0]
        self.assertEqual(trade['side'],'short');self.assertEqual(trade['exit_reason'],'target_at_open')
        self.assertAlmostEqual(trade['exit'],0.99728)
        timed=simulate(rows,{**SPEC,'max_hold_bars':4})[0]
        self.assertEqual(timed['exit_reason'],'time_exit');self.assertEqual(timed['exit_utc'],rows[5]['timestamp_utc'])
    def test_longer_hold_stop_fills_at_observed_open_not_threshold(self):
        rows=[bar('07:45','1.0000','1.0002','1.0002'),bar('08:00','1.0000','1.0000','1.0002'),bar('08:15','0.9980','0.9980','0.9982'),bar('08:30','0.9980','0.9980','0.9982'),bar('08:45','0.9980','0.9980','0.9982'),bar('09:00','0.9980','0.9980','0.9982'),bar('09:15','0.9980','0.9980','0.9982')]
        spec={**SPEC,'max_hold_bars':4,'stop_pips':10,'target_pips':20}
        trade=simulate(rows,spec)[0]
        self.assertEqual(trade['exit_reason'],'stop_at_open')
        self.assertEqual(trade['exit_utc'],rows[2]['timestamp_utc'])
        self.assertLess(trade['net_pips'],-10)

    def test_longer_hold_missing_bar_fails_closed(self):
        rows=[bar('07:45','1.0000','1.0002','1.0002'),bar('08:00','1.0000','1.0000','1.0002'),bar('08:30','1.0001','1.0001','1.0003'),bar('08:45','1.0001','1.0001','1.0003'),bar('09:00','1.0001','1.0001','1.0003'),bar('09:15','1.0001','1.0001','1.0003')]
        with self.assertRaisesRegex(ValueError,'missing bar'):simulate(rows,{**SPEC,'max_hold_bars':4})
    def test_acceleration_requires_two_contiguous_increasing_moves(self):
        rows=[bar('07:30','1.0000','1.0001',1.0002),bar('07:45','1.0001','1.0003',1.0003),bar('08:00',1,1,1.0002),bar('08:15',1,1,1.0002),bar('08:30',1,1,1.0002)]
        spec={**SPEC,'adapter':'two_bar_acceleration_v1','direction':'continuation'}
        self.assertEqual(simulate(rows,spec)[0]['side'],'long')
        rows[1]['bid_close']='1.0002'
        self.assertEqual(simulate(rows,spec),[])
    def test_wick_exact_threshold_is_excluded(self):
        rows=[bar('07:45','1.0006','1.0007',1.0008),bar('08:00',1,1,1.0002),bar('08:15',1,1,1.0002),bar('08:30',1,1,1.0002)]
        rows[0].update({'bid_low':'1.0000','bid_high':'1.0010'})
        spec={**SPEC,'adapter':'wick_rejection_v1','direction':'continuation'}
        self.assertEqual(simulate(rows,spec),[])
        rows[0]['bid_open']='1.0007'
        self.assertEqual(simulate(rows,spec)[0]['side'],'long')
    def test_long_uses_ask_entry_bid_exit_and_costs(self):
        rows=[bar('07:45',1.0,1.0001,1.0002),bar('08:00',1.0000,1.0000,1.0002),bar('08:15',1.0005,1.0005,1.0007),bar('08:30',1,1,1.0002)]
        trade=simulate(rows,SPEC)[0]
        self.assertEqual(trade['side'],'long')
        self.assertAlmostEqual(trade['net_pips'],0.2)

    def test_missing_bar_prevents_trade(self):
        rows=[bar('07:30',1.0,1.0001,1.0002),bar('08:00',1,1,1.0002),bar('08:15',1,1,1.0002),bar('08:30',1,1,1.0002)]
        self.assertEqual(simulate(rows,SPEC),[])

    def test_range_breakout_and_mean_reversion(self):
        rows=[bar(t,1.0,1.0,1.0002) for t in ('06:45','07:00','07:15','07:30','07:45','08:00','08:15','08:30')]
        for row in rows: row.update({'bid_high':1.0001,'bid_low':0.9999})
        rows[4]['bid_close']=1.0002;rows[4]['bid_high']=1.0003
        breakout=simulate(rows,{**SPEC,'adapter':'four_bar_breakout_v1','direction':'continuation'})
        reversal=simulate(rows,{**SPEC,'adapter':'four_bar_mean_reversion_v1','direction':'reversal'})
        self.assertEqual(breakout[0]['side'],'long')
        self.assertEqual(reversal[0]['side'],'short')

    def test_two_bar_reversal_uses_completed_bars(self):
        rows=[bar('07:30',1.0002,1.0000,1.0004),bar('07:45',1.0000,1.0001,1.0002),bar('08:00',1.0,1.0,1.0002),bar('08:15',1.0,1.0,1.0002),bar('08:30',1.0,1.0,1.0002)]
        trades=simulate(rows,{**SPEC,'adapter':'two_bar_reversal_v1','direction':'continuation'})
        self.assertEqual(len(trades),1)
        self.assertEqual(trades[0]['side'],'long')

    def test_inside_bar_break_uses_completed_pattern(self):
        rows=[bar(t,1.0,1.0,1.0002) for t in ('07:15','07:30','07:45','08:00','08:15','08:30')]
        for row in rows: row.update({'bid_high':1.0004,'bid_low':0.9996})
        rows[1].update({'bid_high':1.0002,'bid_low':0.9998})
        rows[2].update({'bid_close':1.0003})
        trades=simulate(rows,{**SPEC,'adapter':'inside_bar_break_v1','direction':'continuation'})
        self.assertEqual(len(trades),1)
        self.assertEqual(trades[0]['side'],'long')

    def test_four_bar_trend_requires_four_aligned_candles(self):
        rows=[bar(t,1.0,1.0001,1.0002) for t in ('06:45','07:00','07:15','07:30','07:45','08:00','08:15','08:30')]
        for row in rows: row.update({'bid_high':1.0002,'bid_low':0.9999})
        spec={**SPEC,'adapter':'four_bar_trend_v1','direction':'continuation'}
        self.assertEqual(simulate(rows,spec)[0]['side'],'long')
        rows[2]['bid_close']=0.9999
        self.assertEqual(simulate(rows,spec),[])

    def test_engulfing_requires_close_beyond_prior_high(self):
        rows=[bar('07:30',1.0002,1.0000,1.0004),bar('07:45',1.0000,1.0004,1.0002),bar('08:00',1,1,1.0002),bar('08:15',1,1,1.0002),bar('08:30',1,1,1.0002)]
        for row in rows: row.update({'bid_high':1.0003,'bid_low':0.9998})
        spec={**SPEC,'adapter':'engulfing_close_v1','direction':'continuation'}
        self.assertEqual(simulate(rows,spec)[0]['side'],'long')
        rows[1]['bid_close']=1.0002
        self.assertEqual(simulate(rows,spec),[])

    def test_range_contraction_requires_smaller_completed_bar(self):
        rows=[bar('07:30',1,1.0001,1.0002),bar('07:45',1,1.0001,1.0002),bar('08:00',1,1,1.0002),bar('08:15',1,1,1.0002),bar('08:30',1,1,1.0002)]
        for row in rows: row.update({'bid_high':1.001,'bid_low':0.999})
        rows[1].update({'bid_high':1.0002,'bid_low':0.9998})
        spec={**SPEC,'adapter':'range_contraction_v1','direction':'continuation'}
        self.assertEqual(simulate(rows,spec)[0]['side'],'long')
        rows[1]['bid_high']=1.002
        self.assertEqual(simulate(rows,spec),[])

    def test_two_bar_momentum_requires_matching_candle_directions(self):
        rows=[bar('07:30',1.0,1.0001,1.0002),bar('07:45',1.0,1.0001,1.0002),bar('08:00',1,1,1.0002),bar('08:15',1,1,1.0002),bar('08:30',1,1,1.0002)]
        spec={**SPEC,'adapter':'two_bar_momentum_v1','direction':'continuation'}
        self.assertEqual(simulate(rows,spec)[0]['side'],'long')
        rows[0]['bid_close']=0.9999
        self.assertEqual(simulate(rows,spec),[])

    def test_previous_day_break_uses_yesterday_not_future(self):
        start=datetime(2024,1,1,tzinfo=timezone.utc);rows=[]
        for i in range(132):
            t=start+timedelta(minutes=15*i)
            rows.append({'timestamp_utc':t.isoformat(),'bid_open':1.0,'bid_close':1.0,'bid_high':1.0002,'bid_low':0.9998,'ask_open':1.0002})
        rows[127]['bid_close']=1.0003
        spec={**SPEC,'adapter':'previous_day_break_v1','direction':'continuation'}
        self.assertEqual(simulate(rows,spec)[0]['side'],'long')

if __name__=='__main__': unittest.main()
