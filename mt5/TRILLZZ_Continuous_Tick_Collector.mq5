// Research-only MT5 Expert Advisor: records ticks; contains no trade functions.
#property strict
input string RequestedSymbol = "";
string current_file="", current_day="";
string DayKey(datetime value){ string s=TimeToString(value,TIME_DATE); StringReplace(s,".",""); return s; }
bool OpenDay(datetime utc){
  string symbol=(RequestedSymbol=="" ? _Symbol : RequestedSymbol); string day=DayKey(utc);
  if(current_day==day && current_file!="") return true;
  current_day=day; current_file="TRILLZZ_TICKS_"+symbol+"_"+day+".csv";
  bool exists=FileIsExist(current_file,FILE_COMMON); int h=FileOpen(current_file,FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_COMMON|FILE_SHARE_READ,',');
  if(h==INVALID_HANDLE){ Print("Cannot open tick file: ",GetLastError()); return false; }
  if(!exists) FileWrite(h,"timestamp_utc","bid","ask","server_utc_offset_minutes"); FileClose(h); return true;
}
int OnInit(){ return(INIT_SUCCEEDED); }
void OnTick(){
  MqlTick tick; if(!SymbolInfoTick((RequestedSymbol=="" ? _Symbol : RequestedSymbol),tick) || tick.bid<=0 || tick.ask<tick.bid) return;
  datetime server=(datetime)(tick.time_msc/1000); int offset=(int)(TimeTradeServer()-TimeGMT()); datetime utc=server-offset;
  if(!OpenDay(utc)) return; int h=FileOpen(current_file,FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_COMMON|FILE_SHARE_READ,',');
  if(h==INVALID_HANDLE) return; FileSeek(h,0,SEEK_END); FileWrite(h,TimeToString(utc,TIME_DATE|TIME_SECONDS),DoubleToString(tick.bid,_Digits),DoubleToString(tick.ask,_Digits),offset/60); FileFlush(h); FileClose(h);
}
