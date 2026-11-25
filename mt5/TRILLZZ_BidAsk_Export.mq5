// Research-only MT5 tick exporter. No trading functions, no orders, no EA logic.
#property script_show_inputs
input string SymbolName = "EURUSD";
input datetime FromServerTime = D'2024.01.01 00:00';
input datetime ToServerTime = D'2024.02.01 00:00';
void OnStart(){
  MqlTick ticks[];
  long count=CopyTicksRange(SymbolName,ticks,COPY_TICKS_INFO,(ulong)FromServerTime*1000,(ulong)ToServerTime*1000);
  if(count<=0){ Print("No ticks exported: ",GetLastError()); return; }
  string name="TRILLZZ_"+SymbolName+"_ticks.csv";
  int h=FileOpen(name,FILE_WRITE|FILE_CSV|FILE_ANSI,',');
  if(h==INVALID_HANDLE){ Print("Cannot open export: ",GetLastError()); return; }
  FileWrite(h,"timestamp","bid","ask");
  for(int i=0;i<ArraySize(ticks);i++)
    if(ticks[i].bid>0 && ticks[i].ask>=ticks[i].bid)
      FileWrite(h,TimeToString((datetime)(ticks[i].time_msc/1000),TIME_DATE|TIME_SECONDS),DoubleToString(ticks[i].bid,_Digits),DoubleToString(ticks[i].ask,_Digits));
  FileClose(h); Print("Research tick export written: ",name);
}
