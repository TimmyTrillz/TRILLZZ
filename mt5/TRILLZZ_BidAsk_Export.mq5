// Research-only MT5 tick exporter. No trading functions, no orders, no EA logic.
#property script_show_inputs
input string TargetSymbol = "EURUSD";
// 2 January is deliberately used for the first bounded probe: 1 January is a
// market holiday and an empty result there must never blacklist a data source.
input datetime FromServerTime = D'2024.01.02 00:00';
// Keep probes bounded.  One UTC/server day is enough to verify whether the
// broker can supply a particular period; a coordinator can schedule more days
// only after each prior file and provenance check succeeds.
input datetime ToServerTime = D'2024.01.03 00:00';
void OnStart(){
  MqlTick ticks[];
  long count=CopyTicksRange(TargetSymbol,ticks,COPY_TICKS_INFO,(ulong)FromServerTime*1000,(ulong)ToServerTime*1000);
  if(count<=0){ Print("No ticks exported: ",GetLastError()); return; }
  string name="TRILLZZ_"+TargetSymbol+"_ticks_"+
              TimeToString(FromServerTime,TIME_DATE)+"_"+
              TimeToString(ToServerTime,TIME_DATE)+".csv";
  StringReplace(name,".","");
  int h=FileOpen(name,FILE_WRITE|FILE_CSV|FILE_ANSI,',');
  if(h==INVALID_HANDLE){ Print("Cannot open export: ",GetLastError()); return; }
  FileWrite(h,"timestamp","bid","ask");
  for(int i=0;i<ArraySize(ticks);i++)
    if(ticks[i].bid>0 && ticks[i].ask>=ticks[i].bid)
      FileWrite(h,TimeToString((datetime)(ticks[i].time_msc/1000),TIME_DATE|TIME_SECONDS),DoubleToString(ticks[i].bid,_Digits),DoubleToString(ticks[i].ask,_Digits));
  FileClose(h); Print("Research tick export written: ",name);
}
