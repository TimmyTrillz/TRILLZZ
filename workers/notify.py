#!/usr/bin/env python3
"""Notify only when TRILLZZ needs a human decision; never sends trading signals."""
from __future__ import annotations
import json,os,smtplib,subprocess,sys
from email.message import EmailMessage
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def toast(title,body):
 script=f'''[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null;$x=New-Object Windows.Data.Xml.Dom.XmlDocument;$x.LoadXml('<toast><visual><binding template="ToastGeneric"><text>{title}</text><text>{body}</text></binding></visual></toast>');[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('TRILLZZ').Show([Windows.UI.Notifications.ToastNotification]::new($x))'''
 subprocess.run(['powershell','-NoProfile','-Command',script],capture_output=True,text=True,timeout=20)
def main():
 p=ROOT/'evidence'/'runtime'/'notification-state.json';state=json.loads(p.read_text()) if p.exists() else {};title='TRILLZZ needs you';body='Open the control room for a required decision.'
 toast(title,body);state={'desktop':'sent','email':'not_configured','message':body};p.write_text(json.dumps(state,indent=2)+'\n');print(json.dumps(state))
if __name__=='__main__':main()
