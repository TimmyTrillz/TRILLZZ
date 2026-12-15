#!/usr/bin/env python3
"""Research-only netting, USD conversion and explicit financing accounting."""
from decimal import Decimal
from financing_stress import apply as financing
from netting_book import NettingBook
from tick_execution import instant

class NettingAccount:
 def __init__(self,balance_usd,max_quote_age_seconds):
  self.cash=Decimal(str(balance_usd));self.max_age=max_quote_age_seconds;self.book=NettingBook();self.quotes={}
  if not self.cash.is_finite() or self.cash<=0 or type(self.max_age) not in (int,float) or not 0<self.max_age<=3600:raise ValueError('invalid account assumptions')
 def quote(self,symbol,bid,ask,time):
  bid=Decimal(str(bid));ask=Decimal(str(ask));when=instant(time)
  if len(symbol)!=6 or not symbol.isalpha() or not symbol.isupper() or not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid quote')
  if symbol in self.quotes and when<self.quotes[symbol][0]:raise ValueError('out-of-order quote')
  self.quotes[symbol]=(when,bid,ask)
 def prices(self,symbol,when):
  when=instant(when)
  if symbol not in self.quotes:raise ValueError('missing quote')
  t,bid,ask=self.quotes[symbol];age=(when-t).total_seconds()
  if age<0 or age>self.max_age:raise ValueError('stale or future quote')
  return bid,ask
 def usd(self,amount,currency,when):
  amount=Decimal(str(amount))
  if not amount.is_finite():raise ValueError('invalid conversion amount')
  if currency=='USD':return amount
  if currency+'USD' in self.quotes:
   bid,ask=self.prices(currency+'USD',when);return amount*(bid if amount>=0 else ask)
  if 'USD'+currency in self.quotes:
   bid,ask=self.prices('USD'+currency,when);return amount/(ask if amount>=0 else bid)
  raise ValueError('missing conversion quote')
 def execute(self,symbol,side,units,fill,commission_usd,time):
  when=instant(time);bid,ask=self.prices(symbol,when);fill=Decimal(str(fill));fee=Decimal(str(commission_usd))
  if not fill.is_finite() or not fee.is_finite() or fill<=0 or fee<0 or (side=='buy' and fill<ask) or (side=='sell' and fill>bid):raise ValueError('invalid or favorable execution')
  self.usd(0,symbol[3:],when)
  change=self.book.execute(symbol,side,units,fill);realized=self.usd(change['realized_quote_currency'],symbol[3:],when)
  self.cash+=realized-fee
  return {'cash_usd':str(self.cash),'realized_usd':str(realized),'net_units':str(change['net_units'])}
 def rollover(self,time,rates):
  report=financing(self.book.positions,time,rates,self.usd);self.cash+=Decimal(report['total_usd']);return report
 def equity(self,time):
  when=instant(time);value=self.cash
  for symbol,p in self.book.positions.items():
   bid,ask=self.prices(symbol,when);units=p['units'];pnl=(bid-p['average'])*units if units>0 else (p['average']-ask)*abs(units)
   value+=self.usd(pnl,symbol[3:],when)
  return value
 def risk(self,time,config):
  initial=Decimal(str(config['initial_balance_usd']));baseline=Decimal(str(config['daily_baseline_usd']));daily=Decimal(str(config['daily_loss_limit_usd']));total=Decimal(str(config['total_loss_limit_usd']));leverage=Decimal(str(config['leverage']));max_positions=config['max_open_positions']
  if any(not x.is_finite() or x<=0 for x in (initial,baseline,daily,total,leverage)) or type(max_positions) is not int or max_positions<1:raise ValueError('invalid risk assumptions')
  eq=self.equity(time);notional=Decimal(0)
  for symbol,p in self.book.positions.items():
   bid,ask=self.prices(symbol,time);mark=bid if p['units']>0 else ask
   notional+=-self.usd(-abs(p['units'])*mark,symbol[3:],time)
  rules=[]
  if baseline-eq>=daily:rules.append('daily_loss')
  if initial-eq>=total:rules.append('total_loss')
  if len(self.book.positions)>max_positions:rules.append('max_open_positions')
  if eq<notional/leverage:rules.append('margin')
  return {'decision':'RISK_BREACH' if rules else 'RESEARCH_ONLY_NOT_FUNDED_RULE_VALIDATION','equity_usd':str(eq),'notional_usd':str(notional),'breaches':rules,'limitations':['Caller must apply every rollover and call risk at every relevant tick and reset.','Financing rates, daily baseline, leverage and limits are unverified assumptions.','No broker-specific margin tiers, netting rules or multi-hop conversion.']}
