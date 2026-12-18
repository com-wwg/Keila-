import os, sqlite3, secrets, string, hashlib, hmac
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from functools import wraps
from flask import Flask, request, redirect, session, render_template, flash, url_for, send_from_directory
from jinja2 import DictLoader

TEMPLATES = {'admin.html': '{% extends "base.html" %}\n{% block content %}\n<div class="title">KEILA ADMIN</div>\n\n{% with msgs=get_flashed_messages(with_categories=true) %}\n{% for cat,msg in msgs %}<div class="section"><b>{{msg}}</b></div>{% endfor %}\n{% endwith %}\n\n<div class="section">\n<h2>Send Announcement</h2>\n<form method="post" action="/admin/announcement">\n<input name="title" placeholder="Announcement title" required>\n<textarea name="message" rows="4" placeholder="Write announcement..." required></textarea>\n<button type="submit">SEND ANNOUNCEMENT</button>\n</form>\n\n{% for a in announcements %}\n<div class="row" style="display:block;margin-top:10px">\n<strong>{{a.title}}</strong><br>\n<small>{{a.created_at}}</small><br>\n{{a.message}}\n</div>\n{% endfor %}\n</div>\n\n<div class="section">\n<h2>Send Message To Registered User</h2>\n<form method="post" action="/admin/support/send">\n<select name="uid" required>\n<option value="">Select registered user</option>\n{% for u in users %}\n<option value="{{u.id}}">{{u.display_name or u.phone}} — {{u.phone}}</option>\n{% endfor %}\n</select>\n<textarea name="message" rows="4" placeholder="Welcome to KEILA AI..." required></textarea>\n<button type="submit">SEND MESSAGE</button>\n</form>\n</div>\n\n<div class="section">\n<h2>Users</h2>\n{% for u in users %}\n<div class="row" style="display:block;margin-bottom:12px">\n<b>{{u.display_name or u.phone}}</b><br>\n<small>{{u.phone}} | ID {{u.id}} | Last seen: {{u.last_seen or "Never"}}</small><br>\n<b>UGX {{\'%.0f\'|format(u.balance or 0)}}</b>\n{% if u.is_blocked %}<span style="color:red"> BLOCKED</span>{% endif %}\n{% if u.is_admin %}<span> ADMIN</span>{% endif %}\n\n<form method="post" action="/admin/user/{{u.id}}/balance" style="margin-top:6px">\n<input name="amount" type="number" step="0.01" value="{{u.balance or 0}}" placeholder="Balance">\n<button>Set Balance</button>\n</form>\n\n<form method="post" action="/admin/user/{{u.id}}/reset-password" style="margin-top:6px">\n<input name="password" type="password" placeholder="New password" required>\n<button>Reset Password</button>\n</form>\n\n<form method="post" action="/admin/user/{{u.id}}/{{"unblock" if u.is_blocked else "block"}}" style="display:inline">\n<button>{{"Unblock" if u.is_blocked else "Block"}}</button>\n</form>\n\n<form method="post" action="/admin/user/{{u.id}}/admin" style="display:inline">\n<input type="hidden" name="value" value="{{0 if u.is_admin else 1}}">\n<button>{{"Remove Admin" if u.is_admin else "Make Admin"}}</button>\n</form>\n</div>\n{% else %}<p>No users.</p>{% endfor %}\n</div>\n\n<div class="section">\n<h2>Deposits</h2>\n{% for t in deposits %}\n<div class="row">\n<div>\n<strong>{{t.phone}}</strong> — UGX {{\'%.0f\'|format(t.amount)}} — {{t.status or t.deposit_status}}\n\n{% if t.deposit_method %}\n<br><small><b>Method:</b> {{t.deposit_method}}</small>\n{% endif %}\n\n{% if t.deposit_agent %}\n<br><small><b>Payment Agent:</b> {{t.deposit_agent}}</small>\n{% endif %}\n\n{% if t.deposit_proof %}\n<br><small><b>Transaction ID:</b> {{t.deposit_proof}}</small>\n{% endif %}\n\n{% if t.deposit_payer_number %}\n<br><small><b>Number that paid:</b> {{t.deposit_payer_number}}</small>\n{% endif %}\n</div>\n\n{% if t.status=="PENDING" %}\n<span>\n<form method="post" action="/admin/transaction/{{t.id}}/approve" style="display:inline">\n<button>Approve</button>\n</form>\n\n<form method="post" action="/admin/transaction/{{t.id}}/reject" style="display:inline">\n<button>Reject</button>\n</form>\n</span>\n{% endif %}\n</div>\n{% else %}\n<p>No deposits.</p>\n{% endfor %}\n</div>\n\n<div class="section">\n<h2>Withdraw Requests</h2>\n{% for w in withdrawals %}\n<div class="row" style="display:block;margin-bottom:10px">\n<strong>{{w.phone}}</strong>\n— UGX {{\'%.0f\'|format(w.amount)}}\n— {{w.status}}\n\n{% if w.reference %}\n<br><small><b>Reference:</b> {{w.reference}}</small>\n{% endif %}\n\n{% if w.mtn_number %}\n<br><small><b>MTN:</b> {{w.mtn_number}}</small>\n{% endif %}\n\n{% if w.airtel_number %}\n<br><small><b>Airtel:</b> {{w.airtel_number}}</small>\n{% endif %}\n\n{% if w.usdt_wallet %}\n<br><small><b>USDT TRC20:</b> {{w.usdt_wallet}}</small>\n{% endif %}\n\n{% if w.status=="PENDING" %}\n<div style="margin-top:8px">\n<form method="post" action="/admin/transaction/{{w.id}}/approve" style="display:inline">\n<button>Approve</button>\n</form>\n<form method="post" action="/admin/transaction/{{w.id}}/reject" style="display:inline">\n<button>Reject</button>\n</form>\n</div>\n{% endif %}\n</div>\n{% else %}\n<p>No withdrawal requests.</p>\n{% endfor %}\n</div>\n\n<div class="section">\n<h2>All Transactions</h2>\n{% for t in tx %}\n<div class="row"><span>{{t.phone}} — {{t.kind}} — UGX {{\'%.0f\'|format(t.amount)}}</span><span>{{t.status}}</span></div>\n{% else %}<p>No transactions.</p>{% endfor %}\n</div>\n\n<div class="section">\n<h2>Gift Codes</h2>\n<form method="post" action="/admin/gift/create">\n<input name="code" placeholder="Code (optional)">\n<input name="amount" type="number" step="0.01" placeholder="Reward UGX" required>\n<input name="max_uses" type="number" min="1" value="1" placeholder="Claim limit">\n<button>Create Gift Code</button>\n</form>\n{% for g in gifts %}\n<div class="row" style="display:block;margin-top:10px">\n<b>{{g.code}}</b> — UGX {{\'%.0f\'|format(g.amount)}} — {{g.claims}}/{{g.max_uses}} claims\n{% if g.enabled %} ACTIVE{% else %} EXPIRED/DISABLED{% endif %}\n<form method="post" action="/admin/gift/{{g.code}}/edit" style="margin-top:5px">\n<input name="amount" type="number" value="{{g.amount}}" required>\n<input name="max_uses" type="number" min="1" value="{{g.max_uses}}" required>\n<button>Save</button>\n</form>\n<form method="post" action="/admin/gift/{{g.code}}/toggle" style="display:inline">\n<button>{{"Disable" if g.enabled else "Enable"}}</button>\n</form>\n<a href="/admin/gift/{{g.code}}/claims"><button type="button">Claims</button></a>\n</div>\n{% else %}<p>No gift codes.</p>{% endfor %}\n</div>\n\n<div class="section">\n<h2>Managers</h2>\n{% for m in managers %}\n<div class="row" style="display:block;margin-bottom:10px">\n<b>{{m.name}}</b> — {{m.role}} — {{m.phone}}\n{% if m.enabled %} ACTIVE{% else %} DISABLED{% endif %}\n<form method="post" action="/admin/manager/edit">\n<input type="hidden" name="id" value="{{m.id}}">\n<input name="name" value="{{m.name}}" required>\n<input name="phone" value="{{m.phone}}" required>\n<input name="role" value="{{m.role}}">\n<input name="avatar" value="{{m.avatar}}">\n<button>Save Manager</button>\n</form>\n<form method="post" action="/admin/manager/{{m.id}}/toggle">\n<button>{{"Disable" if m.enabled else "Enable"}}</button>\n</form>\n</div>\n{% endfor %}\n</div>\n\n<div class="section">\n<h2>Admin Access</h2>\n<p>Admin permissions can be changed from the Users section above.</p>\n</div>\n\n<div class="section">\n<h2>Password Requests</h2>\n{% for r in requests %}\n<div class="row"><span>User {{r.uid}} — {{r.status}}</span></div>\n{% else %}<p>No password requests.</p>{% endfor %}\n</div>\n\n<div class="section">\n<h2>Support Messages</h2>\n{% for m in messages %}\n<div class="row" style="display:block;margin-bottom:8px">\n<b>User {{m.uid}}</b>: {{m.message}}\n<form method="post" action="/admin/support/{{m.uid}}">\n<input name="message" placeholder="Reply">\n<button>Send</button>\n</form>\n</div>\n{% else %}<p>No messages.</p>{% endfor %}\n</div>\n\n<div class="section">\n<h2>Admin Activity</h2>\n<a href="/admin/activity"><button>View Full Activity Log</button></a>\n{% for a in activity %}\n<div class="row"><span>{{a.action}} — {{a.details}}</span><small>{{a.created_at}}</small></div>\n{% endfor %}\n</div>\n\n{% endblock %}', 'admin_activity.html': '{% extends "base.html" %}\n{% block content %}\n<div class="title">Admin Activity</div>\n\n<div class="section">\n{% for a in activity %}\n<div class="row">\n<span>{{ a.action }} — {{ a.details }}</span>\n<small>{{ a.created_at }}</small>\n</div>\n{% else %}\n<p class="muted">No admin activity yet.</p>\n{% endfor %}\n</div>\n\n{% endblock %}', 'admin_gift_claims.html': '{% extends "base.html" %}\n{% block content %}\n<div class="title">Gift Code Claims</div>\n\n<div class="section">\n<h2>{{ code }}</h2>\n\n{% for c in claims %}\n<div class="row">\n<span>{{ c.display_name or c.phone or ("User " ~ c.uid) }}</span>\n<span>{{ c.claimed_at }}</span>\n</div>\n{% else %}\n<p class="muted">No claims yet.</p>\n{% endfor %}\n\n</div>\n{% endblock %}', 'ai_mining.html': '{% extends \'base.html\' %}{% block content %}\n<div class="ai-head"><div><div class="title ai-title">KEILA AI</div><div class="ai-subtitle">LIVE ROBOTS • AI MINING LAB</div></div><div class="live-pill"><span></span> LIVE</div></div>\n\n<section class="robot-lab real-infrastructure">\n  <div class="lab-title"><b>REAL COMPUTING INFRASTRUCTURE</b><span>● PHOTO GALLERY</span></div>\n  <div class="mining-photo-grid"><figure><img src="https://cdn.sanity.io/images/2iccs2ie/production/b5351a2b3e8081368c6a86952efa7eeef93a51ab-2048x1364.jpg" alt="Hut 8 ASIC mining machines"><figcaption>Hut 8 ASIC mining racks</figcaption></figure><figure><img src="https://cdn.sanity.io/images/2iccs2ie/production/55b5988ae4983b58015c2b41ebbd17daf2c332b9-2048x1152.jpg" alt="Hut 8 Vega data centre"><figcaption>Industrial data centre</figcaption></figure></div>\n  <p class="muted">Photographs show real industrial computing and mining infrastructure. They are illustrative and do not represent live monitoring of a specific machine assigned to your account.</p>\n</section>\n\n<section class="live-panel">\n  <div class="section-heading"><span class="pulse-dot"></span><b>AI Machine Network</b><span class="online">ALL SYSTEMS ONLINE</span></div>\n  <p class="muted">Each machine has its own AI operating unit and live activity feed.</p>\n  <div class="mini-robots">{% for code,p in plans.items() %}<div class="mini-robot"><div class="mini-bot"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="6" width="16" height="13" rx="3"/><path d="M12 2v4M8 11h.01M16 11h.01M9 15h6M2 11v4m20-4v4"/></svg></div><b>{{code}}</b><small>{{p.series}} AI</small><span>● ACTIVE</span></div>{% endfor %}</div>\n</section>\n\n<section class="points-card">\n  <div><div class="muted">Referral AI Points</div><div class="points-value" id="pointsValue">{{points}}</div><small>Earn 10 points when a person you invited makes an approved deposit through your referral link.</small></div>\n  <a class="button" href="/invite">INVITE PEOPLE</a>\n</section>\n\n<section class="mining-tools">\n  <div class="section-heading"><b>Mining Tools</b><span class="muted">Promotional credits</span></div>\n  <div class="tool-note">These miners generate <b>in-app promotional credits</b>. They are separate from your withdrawable wallet balance.</div>\n  <div class="tool-grid">\n  {% for t in tool_catalog %}<div class="tool-card"><div class="tool-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20 14 4l6 4-10 16zM11 9l5 3M7 15l5 3"/></svg></div><h3>{{t.name}}</h3><div class="tool-cost">{{t.cost}} points</div><div class="tool-rate">UGX <b>{{\'{:,.2f}\'.format(t.rate)}}</b> / second</div><div class="tool-capacity">Capacity: UGX {{\'{:,.0f}\'.format(t.capacity)}}</div><form method="post" action="/ai-mining/buy/{{loop.index0}}"><button class="button">ACTIVATE</button></form></div>{% endfor %}\n  </div>\n</section>\n\n<section class="active-miners"><div class="section-heading"><b>My Active Miners</b><span class="muted">Updates every second</span></div>\n{% for m in tools %}<div class="miner-row" data-rate="{{m.rate}}" data-earned="{{m.earned}}" data-capacity="{{m.capacity}}"><div><b>{{m.tool_name}}</b><small>{{m.points_cost}} points · {{\'{:,.2f}\'.format(m.rate)}} UGX/sec</small></div><div class="miner-earned">UGX <span>0.00</span></div></div>{% else %}<div class="muted">No mining tools active yet.</div>{% endfor %}\n</section>\n\n<script>\n(function(){\n  const rows=document.querySelectorAll(\'.miner-row\');\n  rows.forEach(row=>{let base=parseFloat(row.dataset.earned||0),rate=parseFloat(row.dataset.rate||0),cap=parseFloat(row.dataset.capacity||0),start=Date.now(); const out=row.querySelector(\'.miner-earned span\'); function tick(){let v=Math.min(cap,base+rate*(Date.now()-start)/1000);out.textContent=v.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});} tick(); setInterval(tick,1000);});\n})();\n</script>\n{% endblock %}\n', 'base.html': '<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><meta name="theme-color" content="#000"><link rel="manifest" href="/static/manifest.json"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="KEILA AI"><title>{{title or \'KEILA AI\'}}</title><link rel="stylesheet" href="/static/css/keila.css"><style>html,body{-ms-touch-action:manipulation;touch-action:manipulation}body{-webkit-text-size-adjust:100%}.announcement-backdrop{position:fixed;inset:0;background:rgba(0,0,0,.82);backdrop-filter:blur(5px);display:flex;align-items:center;justify-content:center;padding:20px;z-index:1000}.announcement-backdrop.hidden{display:none}.announcement-modal{position:relative;width:min(430px,100%);border:1px solid #00baff;border-radius:24px;background:linear-gradient(145deg,#03121b,#000);box-shadow:0 0 35px rgba(0,190,255,.35);padding:26px 20px 20px;text-align:center;animation:announcementIn .28s ease-out}.announcement-close{position:absolute;right:12px;top:8px;width:38px;height:38px;border:1px solid #1683ff;border-radius:50%;background:#00131c;color:#fff;font-size:28px;line-height:30px}.announcement-icon{font-size:44px;color:#00baff}.announcement-kicker{color:#00baff;font-size:12px;letter-spacing:2px;font-weight:bold;margin-top:2px}.announcement-modal h2{margin:7px 0 18px;color:#fff;font-size:25px}.announcement-line{text-align:left;border:1px solid #123c50;border-radius:14px;padding:12px;margin:9px 0;background:rgba(0,20,30,.55)}.announcement-line b{display:block;color:#00c8ff;margin-bottom:4px}.announcement-line span{color:#ddd;font-size:13px;line-height:1.4}.announcement-btn{margin-top:12px}@keyframes announcementIn{from{opacity:0;transform:translateY(18px) scale(.97)}to{opacity:1;transform:translateY(0) scale(1)}}\n</style></head><body><div class="keila-lightning-bg" aria-hidden="true">\n<div class="flash"></div>\n<div class="bolt"></div><div class="bolt"></div><div class="bolt"></div><div class="bolt"></div>\n<div class="bolt"></div><div class="bolt"></div><div class="bolt"></div><div class="bolt"></div>\n<div class="flash"></div><div class="flash"></div>\n</div><div class="keila-green-waves" aria-hidden="true">\n<div class="green-wave wave-1"></div>\n<div class="green-wave wave-2"></div>\n<div class="green-wave wave-3"></div>\n<div class="green-wave wave-4"></div>\n<div class="green-wave wave-5"></div>\n<div class="green-wave wave-6"></div>\n<div class="green-wave wave-7"></div>\n<div class="green-wave wave-8"></div>\n<div class="green-wave wave-9"></div>\n<div class="green-wave wave-10"></div>\n<div class="green-wave wave-11"></div>\n<div class="green-wave wave-12"></div>\n</div><div class="page"><div class="box">{% with messages=get_flashed_messages(with_categories=true) %}{% for cat,msg in messages %}<div class="flash {{cat}}">{{msg}}</div>{% endfor %}{% endwith %}{% block content %}{% endblock %}</div></div>{% include \'nav.html\' %}{% if show_announcement|default(false) %}<div class="announcement-backdrop" id="announcementPopup"><div class="announcement-modal" role="dialog" aria-modal="true" aria-labelledby="announcementTitle"><button class="announcement-close" type="button" onclick="closeAnnouncement()" aria-label="Close">×</button><div class="announcement-icon">♧</div><div class="announcement-kicker">KEILA AI</div><h2 id="announcementTitle">{{ announcement_popup.title }}</h2><div class="announcement-line"><b>{{ announcement_popup.title }}</b><span>{{ announcement_popup.message }}</span></div><button class="button announcement-btn" type="button" onclick="closeAnnouncement()">CONTINUE</button></div></div><script>function closeAnnouncement(){var p=document.getElementById(\'announcementPopup\');if(p)p.classList.add(\'hidden\')}document.addEventListener(\'keydown\',function(e){if(e.key===\'Escape\')closeAnnouncement()});</script>{% endif %}</body></html>\n', 'card.html': '{% extends \'base.html\' %}\n{% block content %}\n<div class="page-head"><a class="back-btn" href="/my">←</a><h1>Card</h1><div class="head-spacer"></div></div>\n<section class="section card-save">\n  <h2>Withdrawal details</h2>\n  <p class="muted">These details are used by the Withdraw page as your payout destination.</p>\n  <div class="saved-row"><span>MTN UG</span><b>{{ user.mtn_number or \'Not saved\' }}</b></div>\n  <div class="saved-row"><span>Airtel UG</span><b>{{ user.airtel_number or \'Not saved\' }}</b></div>\n  <div class="saved-row"><span>USDT TRC20</span><b class="wallet-text">{{ user.usdt_wallet or \'Not saved\' }}</b></div>\n  <a class="button primary as-button" href="/account">EDIT CARD DETAILS</a>\n  <a class="button as-button" href="/withdraw">BACK TO WITHDRAW</a>\n</section>\n{% endblock %}\n', 'deposit.html': '{% extends \'base.html\' %}\n{% block content %}\n\n<style>\n.deposit-wrap{max-width:520px;margin:20px auto}\n.deposit-modal{background:#071426;border:1px solid #1683ff;border-radius:18px;padding:24px;box-shadow:0 12px 35px rgba(0,0,0,.35)}\n.deposit-title{font-size:22px;font-weight:800;margin-bottom:8px}\n.deposit-sub{opacity:.78;margin-bottom:20px;line-height:1.55}\n.deposit-input{width:100%;box-sizing:border-box;padding:14px;border-radius:12px;border:1px solid #29415f;background:#030b18;color:#fff;font-size:17px;margin-bottom:14px}\n.deposit-btn{width:100%;border:0;border-radius:12px;padding:14px;background:#1683ff;color:white;font-weight:800;font-size:16px;margin-top:8px}\n.method-btn{margin-bottom:10px}\n.error{color:#ff6969;margin-bottom:12px;font-weight:700}\n.success{color:#35d07f;font-weight:800}\n.agent{padding:16px;border-radius:14px;background:#030b18;border:1px solid #29415f;margin:14px 0}\n.agent-number{font-size:21px;font-weight:900;margin-top:5px}\n.countdown{font-size:28px;font-weight:900;text-align:center;margin:18px 0}\n.note{font-size:13px;opacity:.7;line-height:1.5}\n</style>\n\n<div class="deposit-wrap">\n<div class="deposit-modal">\n\n{% if stage=="amount" %}\n\n<div class="deposit-title">KEILA PAYMENT AGENT 626</div>\n<div class="deposit-sub">Enter the amount you want to deposit. Minimum required deposit: <b>UGX 20,000</b>.</div>\n\n{% if error %}<div class="error">{{error}}</div>{% endif %}\n\n<form method="post">\n<input type="hidden" name="action" value="start">\n<input class="deposit-input" name="amount" type="number" min="20000" step="1" placeholder="Amount (UGX)" required>\n<button class="deposit-btn" type="submit">Continue</button>\n</form>\n\n{% elif stage=="method" %}\n\n<div class="deposit-title">Choose Airtel or MTN</div>\n<div class="deposit-sub">Choose the mobile-money network you will use to make the payment.</div>\n\n{% if error %}<div class="error">{{error}}</div>{% endif %}\n\n<form method="post">\n<input type="hidden" name="action" value="method">\n<button class="deposit-btn method-btn" name="method" value="Airtel" type="submit">Airtel</button>\n<button class="deposit-btn method-btn" name="method" value="MTN" type="submit">MTN</button>\n</form>\n\n{% elif stage=="agent" %}\n\n<div class="deposit-title">Payment instructions</div>\n<div class="deposit-sub">Send the exact amount below to the payment agent.</div>\n\n<div class="agent">\n<div>Send money to</div>\n<div class="agent-number">0758878297</div>\n<div style="margin-top:5px;font-weight:800">Shakila Nantongo</div>\n</div>\n\n<div class="agent">\n<div>Payment method</div>\n<div class="agent-number">{{deposit.payment_method}}</div>\n</div>\n\n<div class="agent">\n<div>Amount</div>\n<div class="agent-number">UGX {{ "{:,.0f}".format(deposit.amount) }}</div>\n</div>\n\n<div id="redirectBox" class="note" style="text-align:center;padding:15px">\nPreparing payment instructions...\n</div>\n\n<div id="agentBox" style="display:none">\n<div class="countdown" id="countdown">30:00</div>\n\n<div class="note">\nYou have 30 minutes to complete this payment. You may leave this page to send the money.\nWhen you return to Deposit before the timer expires, you will be taken back to the payment-proof popup.\n</div>\n\n<button class="deposit-btn" type="button" onclick="location.reload()">I have made the payment</button>\n</div>\n\n<script>\nsetTimeout(function(){\n    document.getElementById(\'redirectBox\').style.display=\'none\';\n    document.getElementById(\'agentBox\').style.display=\'block\';\n},800);\n\nconst expiry={{ deposit.expires_at|tojson }};\n\nfunction updateTimer(){\n    const left=Math.max(0,Date.parse(expiry)-Date.now());\n\n    if(left<=0){\n        document.getElementById(\'countdown\').textContent=\'EXPIRED\';\n        setTimeout(function(){ location.href="{{ url_for(\'deposit\') }}"; },700);\n        return;\n    }\n\n    const total=Math.floor(left/1000);\n    const m=Math.floor(total/60);\n    const sec=total%60;\n\n    document.getElementById(\'countdown\').textContent=\n        String(m).padStart(2,\'0\')+\':\'+String(sec).padStart(2,\'0\');\n}\nupdateTimer();\nsetInterval(updateTimer,1000);\n</script>\n\n{% elif stage=="proof" %}\n\n<div class="deposit-title">Confirm Payment</div>\n<div class="deposit-sub">\nEnter the details of the payment you made.\n</div>\n\n<div class="agent">\n<div>Amount</div>\n<div class="agent-number">UGX {{ "{:,.0f}".format(deposit.amount) }}</div>\n</div>\n\n<div class="agent">\n<div>Payment method</div>\n<div class="agent-number">{{deposit.payment_method}}</div>\n</div>\n\n<div class="agent">\n<div>Payment agent</div>\n<div class="agent-number">0758878297</div>\n<div style="margin-top:5px">Shakila Nantongo</div>\n</div>\n\n<div id="countdown" class="countdown">30:00</div>\n\n{% if error %}<div class="error">{{error}}</div>{% endif %}\n\n<form method="post" id="proofForm">\n<input type="hidden" name="action" value="proof">\n\n<label>Transaction ID</label>\n<input class="deposit-input" name="proof" type="text" placeholder="Enter transaction ID" required>\n\n<label>Number that made the payment</label>\n<input class="deposit-input" name="payer_number" type="tel" placeholder="Enter the number that paid" required>\n\n<button class="deposit-btn" type="submit">Submit Payment Request</button>\n</form>\n\n<div class="note">\nThe 30-minute expiry is controlled by the server. If it expires before submission,\nthis deposit attempt closes and the next Deposit starts again from the amount popup.\n</div>\n\n<script>\nconst expiry={{ deposit.expires_at|tojson }};\n\nfunction updateTimer(){\n    const left=Math.max(0,Date.parse(expiry)-Date.now());\n\n    if(left<=0){\n        document.getElementById(\'countdown\').textContent=\'EXPIRED\';\n        document.getElementById(\'proofForm\').style.display=\'none\';\n        setTimeout(function(){ location.href="{{ url_for(\'deposit\') }}"; },700);\n        return;\n    }\n\n    const total=Math.floor(left/1000);\n    const m=Math.floor(total/60);\n    const sec=total%60;\n\n    document.getElementById(\'countdown\').textContent=\n        String(m).padStart(2,\'0\')+\':\'+String(sec).padStart(2,\'0\');\n}\n\nupdateTimer();\nsetInterval(updateTimer,1000);\n</script>\n\n{% elif stage=="review" %}\n\n<div class="deposit-title success">Payment submitted successfully</div>\n\n<div class="deposit-sub">\n<b>Payment submitted successfully.</b><br>\n<b>Payment request submitted successfully.</b><br>\nYour deposit is now <b>pending admin approval</b>.\n</div>\n\n<div class="agent">\n<div>Status</div>\n<div class="agent-number">PENDING ADMIN APPROVAL</div>\n</div>\n\n<div class="agent">\n<div>Amount</div>\n<div class="agent-number">UGX {{ "{:,.0f}".format(deposit.amount) }}</div>\n</div>\n\n<div class="agent">\n<div>Payment method</div>\n<div class="agent-number">{{deposit.payment_method}}</div>\n</div>\n\n<div class="agent">\n<div>Transaction ID</div>\n<div class="agent-number" style="font-size:17px;word-break:break-all">{{deposit.proof}}</div>\n</div>\n\n<div class="agent">\n<div>Number that paid</div>\n<div class="agent-number">{{deposit.payer_number}}</div>\n</div>\n\n<div class="note">\nYour payment request has been sent to the administrator for verification.\nYour wallet will only be credited after approval.\n</div>\n\n{% endif %}\n\n</div>\n</div>\n\n{% endblock %}\n', 'download.html': '{% extends \'base.html\' %}\n{% block content %}\n<div class="download-page">\n  <div class="download-top"><a class="back-btn" href="/my">←</a><h1>Download App</h1><div class="top-spacer"></div></div>\n\n  <section class="download-card app-card">\n    <div class="app-icon">\n      <div class="circuit">⌁</div>\n      <strong>KEILA</strong><span>AI</span>\n    </div>\n    <h2>KEILA AI</h2>\n    <p class="install-version">Install on iPhone &amp; Android · v1.0.0</p>\n    <button id="installBtn" class="install-btn" type="button">⇩ &nbsp; Install App</button>\n    <p id="installHint" class="install-hint">Use this button when your browser offers installation.</p>\n  </section>\n\n  <section class="download-card instruction-card">\n    <h3>♡ &nbsp; iPhone / iPad</h3>\n    <p>↗ &nbsp; <b>1.</b> Open this page in Safari and tap the Share button.</p>\n    <p>⊞ &nbsp; <b>2.</b> Choose <b>“Add to Home Screen”</b>.</p>\n    <p><b>3.</b> Tap <b>“Add”</b> — the KEILA AI icon appears on your home screen.</p>\n    <p><b>4.</b> Open it and sign in with your existing account.</p>\n  </section>\n\n  <section class="download-card instruction-card">\n    <h3>▯ &nbsp; Android</h3>\n    <p><b>1.</b> Tap <b>“Install App”</b> above, or open the browser menu.</p>\n    <p><b>2.</b> Choose <b>“Install app”</b> or <b>“Add to Home screen”</b>.</p>\n    <p><b>3.</b> Confirm the installation.</p>\n    <p><b>4.</b> Open KEILA AI from your home screen and sign in.</p>\n  </section>\n\n  <section class="download-note">\n    <b>KEILA AI</b><br>Fast access from your home screen. Your existing account remains the same.\n  </section>\n</div>\n<script>\nlet deferredPrompt=null;\nconst installBtn=document.getElementById(\'installBtn\');\nconst installHint=document.getElementById(\'installHint\');\nwindow.addEventListener(\'beforeinstallprompt\',e=>{e.preventDefault();deferredPrompt=e;installBtn.style.display=\'block\';installHint.textContent=\'Tap Install App to add KEILA AI to your home screen.\';});\ninstallBtn.addEventListener(\'click\',async()=>{\n  if(!deferredPrompt){installHint.textContent=\'If no install prompt appears, open your browser menu and choose “Install app” or “Add to Home screen”.\';return;}\n  deferredPrompt.prompt();\n  await deferredPrompt.userChoice;\n  deferredPrompt=null;\n});\nwindow.addEventListener(\'appinstalled\',()=>{installBtn.textContent=\'✓ App Installed\';installHint.textContent=\'KEILA AI has been added to your device.\';});\nif(\'serviceWorker\' in navigator){window.addEventListener(\'load\',()=>navigator.serviceWorker.register(\'/service-worker.js\').catch(()=>{}));}\n</script>\n{% endblock %}\n', 'form.html': '{% extends \'base.html\' %}{% block content %}<div class="title">{{title}}</div><form method="post" action="{{action}}">{% for name,label,typ in fields %}<div class="field"><input name="{{name}}" type="{{typ}}" placeholder="{{label}}" min="1" required></div>{% endfor %}<button class="button" type="submit">Submit</button></form>{% endblock %}\n', 'gift.html': '{% extends \'base.html\' %}{% block content %}<div class="title">Gift code</div><div class="section"><h2>🎁 Redeem a gift code</h2><form method="post"><div class="field"><input name="code" placeholder="KEILA AI" required></div><button class="button">Claim extra cash</button></form><p class="muted">Gift codes are issued by the manager and can be redeemed once.</p></div>{% endblock %}\n', 'home.html': '{% extends \'base.html\' %}\n{% block content %}\n<style>\n.home{padding:0 0 12px;font-family:Georgia,\'Times New Roman\',serif}\n.home-head{display:flex;align-items:center;justify-content:space-between;padding:6px 2px 18px}\n.home-brand{display:flex;align-items:center;gap:10px;font-size:30px;font-weight:bold;letter-spacing:.4px}\n.brand-mark{width:52px;height:52px;border:1px solid #1683ff;border-radius:15px;background:#061522;display:flex;align-items:center;justify-content:center;color:#00c8ff;font-size:24px;font-weight:bold;box-shadow:0 0 14px rgba(0,190,255,.18)}\n.brand-copy small{display:block;color:#00baff;font-size:12px;letter-spacing:2px;margin-top:2px}\n.message-link{text-decoration:none;color:#fff;text-align:center;min-width:58px}\n.message-icon{width:38px;height:38px;display:flex;align-items:center;justify-content:center;margin:auto}.message-icon svg{width:32px;height:32px;fill:none;stroke:#08bde8;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}.message-label{font-size:13px;margin-top:5px;color:#08bde8;font-weight:bold}\n.hero2{position:relative;overflow:hidden;border:1px solid #008dcc;border-radius:22px;background:#000;box-shadow:0 0 18px rgba(0,190,255,.14);height:190px;margin-bottom:16px}\n.hero2-slide{position:absolute;inset:0;opacity:0;transition:opacity .3s ease;pointer-events:none}.hero2-slide.active{opacity:1;pointer-events:auto}\n.hero2-slide img{width:100%;height:100%;object-fit:cover;display:block;filter:brightness(.52);transform-origin:center center}.hero2-slide.active:first-child img{animation:axeAutoMove 18s ease-in-out infinite}.hero2-slide.active:nth-child(2) img{animation:robotAutoMove 20s ease-in-out infinite alternate}.hero2-slide.active:nth-child(3) img{animation:heroPan 22s ease-in-out infinite alternate-reverse}@keyframes axeAutoMove{0%{transform:scale(1.02) translate3d(0,0,0) rotate(-1deg)}25%{transform:scale(1.015) translate3d(-2px,-3px,0) rotate(1deg)}50%{transform:scale(1.025) translate3d(3px,0,0) rotate(-1deg)}75%{transform:scale(1.015) translate3d(-2px,3px,0) rotate(1deg)}100%{transform:scale(1.02) translate3d(0,0,0) rotate(-1deg)}}@keyframes robotAutoMove{from{transform:scale(1.02) translate3d(-1%,0,0)}to{transform:scale(1.025) translate3d(1%,-1%,0)}}@keyframes heroPan{from{transform:scale(1.03) translateX(-1%)}to{transform:scale(1.025) translateX(1%)}}\n.hero2-overlay{position:absolute;left:18px;right:18px;bottom:20px}.hero2-title{font-size:21px;color:#09c8ff;font-weight:bold;margin-bottom:7px}.hero2-text{font-size:14px;line-height:1.45;color:#fff}\n.hero2-arrow{position:absolute;top:50%;transform:translateY(-50%);width:42px;height:42px;border:1px solid #00baff;border-radius:50%;background:rgba(0,0,0,.45);color:#fff;font-size:29px;line-height:34px;z-index:3;cursor:pointer}.hero2-arrow.left{left:10px}.hero2-arrow.right{right:10px}\n.hero2-dots{position:absolute;bottom:8px;left:50%;transform:translateX(-50%);display:flex;gap:6px;z-index:3}.hero2-dot{width:8px;height:8px;border-radius:50%;background:#777}.hero2-dot.active{width:25px;border-radius:7px;background:#08bde8}\n.home-stats{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:14px}.stat-card{display:block;text-decoration:none;color:#111;background:#fff;border-radius:13px;overflow:hidden;box-shadow:0 0 10px rgba(0,190,255,.10);min-height:82px}.stat-value{display:flex;align-items:center;justify-content:center;min-height:50px;padding:6px 4px;font-size:18px;font-weight:bold;word-break:break-word}.stat-label{background:#08bde8;color:#fff;text-align:center;padding:7px 4px;font-size:12px;min-height:32px}\n.home-stats.three{grid-template-columns:repeat(3,1fr);gap:8px}.home-stats.three .stat-card{min-height:78px}.home-stats.three .stat-value{min-height:46px;font-size:17px}.home-stats.three .stat-label{font-size:10px;padding:7px 2px;min-height:30px}\n.news{border:1px solid #008dcc;border-radius:17px;background:rgba(0,0,0,.58);padding:15px;margin-top:2px}.news-head{display:flex;align-items:center;gap:8px;font-size:22px;font-weight:bold;margin-bottom:14px}.news-head .more{margin-left:auto;color:#08bde8;text-decoration:none;font-size:15px}.news-head span{color:#08bde8;font-size:29px}.news-item{border:1px solid #123c50;border-radius:12px;padding:10px;margin-top:10px;background:rgba(0,0,0,.42)}.news-item strong{color:#9befff;display:block;margin-bottom:6px}.news-item p{margin:0;color:#ddd;line-height:1.35;font-size:12px}\n@media(max-width:480px){.home-brand{font-size:25px}.brand-mark{width:47px;height:47px}.hero2{height:250px}.hero2-title{font-size:19px}.hero2-text{font-size:13px}.stat-value{font-size:17px}.stat-label{font-size:11px}.home-stats.three .stat-value{font-size:16px}.home-stats.three .stat-label{font-size:9px}}\n</style>\n\n<div class="home">\n  <div class="home-head">\n    <div class="home-brand"><div class="brand-mark">CX</div><div class="brand-copy">KEILA AI<small>AI PLATFORM</small></div></div>\n    <a class="message-link" href="{{ url_for(\'support\') }}" aria-label="Open customer support"><div class="message-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5 9 9 0 0 1-4-.9L3 21l1.9-5.5a9 9 0 0 1-.9-4A8.5 8.5 0 0 1 12.5 3H13a8.5 8.5 0 0 1 8 8z"/><path d="M8 12h8M8 9h5"/></svg></div><div class="message-label">Support</div></a>\n  </div>\n\n  <div class="hero2" id="homeHero">\n    <div class="hero2-slide active"><img src="https://cdn.zeebiz.com/sites/default/files/2024/11/19/332169-photo-1541185933-ef5d8ed016c2.jpg?im=FitAndFill%3D%281200%2C900%29" alt="Real SpaceX Falcon 9 rocket launch"><div class="hero2-overlay"><div class="hero2-title">REAL ROCKET TECHNOLOGY</div><div class="hero2-text">Explore the engineering behind next-generation technology and innovation.</div></div></div>\n    <div class="hero2-slide"><img src="https://cdn.sanity.io/images/2iccs2ie/production/55b5988ae4983b58015c2b41ebbd17daf2c332b9-2048x1152.jpg" alt="Hut 8 Vega data center building"><div class="hero2-overlay"><div class="hero2-title">INDUSTRIAL DATA CENTRES</div><div class="hero2-text">Real computing infrastructure built for high-performance operations.</div></div></div>\n    <div class="hero2-slide"><img src="https://cdn.sanity.io/images/2iccs2ie/production/b5351a2b3e8081368c6a86952efa7eeef93a51ab-2048x1364.jpg" alt="Hut 8 liquid cooled ASIC mining machines"><div class="hero2-overlay"><div class="hero2-title">HUT 8 COMPUTE MACHINES</div><div class="hero2-text">See real ASIC mining equipment and high-density computing systems.</div></div></div>\n    <div class="hero2-slide"><img src="/static/server.jpg" alt="KEILA AI dashboard"><div class="hero2-overlay"><div class="hero2-title">Stay Connected</div><div class="hero2-text">Visit Customer Support whenever you need assistance, and use the navigation bar to explore your account.</div></div></div>\n    <button class="hero2-arrow left" type="button" aria-label="Previous" onclick="heroMove(-1)">‹</button><button class="hero2-arrow right" type="button" aria-label="Next" onclick="heroMove(1)">›</button>\n    <div class="hero2-dots"><span class="hero2-dot active"></span><span class="hero2-dot"></span><span class="hero2-dot"></span><span class="hero2-dot"></span></div>\n  </div>\n\n  <div class="home-stats">\n    <a class="stat-card" href="{{ url_for(\'deposit\') }}">\n      <div class="stat-value">\n        {% if latest_deposit %}\n          UGX {{ \'{:,.0f}\'.format(latest_deposit.amount) }}\n        {% else %}\n          UGX 0\n        {% endif %}\n      </div>\n      <div class="stat-label">Deposit details</div>\n      {% if latest_deposit %}<small>{{ latest_deposit.status }}</small>{% endif %}\n    </a>\n\n    <a class="stat-card" href="{{ url_for(\'withdraw\') }}">\n      <div class="stat-value">\n        {% if pending_withdrawal %}\n          UGX {{ \'{:,.0f}\'.format(pending_withdrawal.amount) }}\n        {% else %}\n          UGX 0\n        {% endif %}\n      </div>\n      <div class="stat-label">Withdraw details</div>\n      {% if pending_withdrawal %}<small>{{ pending_withdrawal.status }}</small>{% endif %}\n    </a>\n    <a class="stat-card" href="{{ url_for(\'income\') }}"><div class="stat-value">UGX {{ \'{:,.0f}\'.format(ai_income) }}</div><div class="stat-label">AI Income</div></a>\n    <a class="stat-card" href="{{ url_for(\'income\') }}"><div class="stat-value">UGX {{ \'{:,.0f}\'.format(today) }}</div><div class="stat-label">Today\'s earnings</div></a>\n  </div>\n\n  <div class="home-stats three">\n    <a class="stat-card" href="{{ url_for(\'invite\') }}"><div class="stat-value">{{ invite_count }}</div><div class="stat-label">Invite Count</div></a>\n    <a class="stat-card" href="{{ url_for(\'my_team\') }}"><div class="stat-value">{{ team_count }}</div><div class="stat-label">Team Count</div></a>\n    <a class="stat-card" href="{{ url_for(\'income\') }}"><div class="stat-value">UGX {{ \'{:,.0f}\'.format(team_income) }}</div><div class="stat-label">Team income</div></a>\n  </div>\n\n  <div class="news">\n    <div class="news-head"><svg viewBox="0 0 24 24" aria-hidden="true" style="width:26px;height:26px;fill:none;stroke:#08bde8;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round"><path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5 9 9 0 0 1-4-.9L3 21l1.9-5.5a9 9 0 0 1-.9-4A8.5 8.5 0 0 1 12.5 3H13a8.5 8.5 0 0 1 8 8z"/></svg> Customer Support <a class="more" href="{{ url_for(\'support\') }}">Open support</a></div>\n    {% if announcement %}\n    <div class="news-item">\n      <strong>{{ announcement.title }}</strong>\n      <p>{{ announcement.message }}</p>\n    </div>\n    {% endif %}\n    <div class="news-item"><strong>Deposit assistance</strong><p>Visit Deposit Details to submit a deposit request and check its approval status. If you need help, send our support team a message.</p></div>\n  </div>\n</div>\n\n<script>\n(function(){\n  const slides=document.querySelectorAll(\'.hero2-slide\'),dots=document.querySelectorAll(\'.hero2-dot\');let i=0;\n  window.heroMove=function(step){slides[i].classList.remove(\'active\');dots[i].classList.remove(\'active\');i=(i+step+slides.length)%slides.length;slides[i].classList.add(\'active\');dots[i].classList.add(\'active\')};\n  setInterval(function(){heroMove(1)},10000);\n})();\n</script>\n{% endblock %}\n', 'income.html': '{% extends \'base.html\' %}{% block content %}\n<div class="title">Income</div>\n<div class="section">\n<h2 style="color:#00baff;margin-top:0">My AI Machines</h2>\n{% for p in products %}\n{% set started = p.purchased_at %}\n<div style="border:1px solid #008dcc;border-radius:18px;padding:15px;margin:12px 0;background:rgba(0,0,0,.45)">\n  <div style="display:flex;justify-content:space-between;gap:10px"><b>{{p.name}}</b><span style="color:{% if p.status==\'ACTIVE\' %}#70ffad{% else %}#aaa{% endif %}">{{p.status}}</span></div>\n  <div style="color:#aaa;font-size:13px;margin-top:7px">Daily income: UGX {{\'{:,.0f}\'.format(p.daily_income)}} · Duration: {{p.lock_days}} days</div>\n  <div style="color:#aaa;font-size:13px;margin-top:5px">Total income: UGX {{\'{:,.0f}\'.format(p.total_income)}} · Earned: UGX {{\'{:,.0f}\'.format(p.earned_income or 0)}}</div>\n  {% if p.status==\'ACTIVE\' %}\n  <div style="color:#00c8ff;font-size:13px;margin-top:7px">Income tracking active · {{p.lock_days}} day lock</div>\n  {% else %}<div style="color:#aaa;font-size:13px;margin-top:7px">Machine cycle completed.</div>{% endif %}\n</div>\n{% else %}<p>No AI machines yet.</p>{% endfor %}\n</div>\n<div class="section"><h2 style="color:#00baff;margin-top:0">Transaction History</h2><table class="table"><tr><th>Type</th><th>Amount</th><th>Status</th></tr>{% for t in tx %}<tr><td>{{t.kind}}</td><td>UGX {{\'{:,.0f}\'.format(t.amount)}}</td><td>{{t.status}}</td></tr>{% else %}<tr><td colspan="3">No transactions yet.</td></tr>{% endfor %}</table></div>\n{% endblock %}\n', 'invest.html': '{% extends \'base.html\' %}{% block content %}\n<div class="ai-head"><div><div class="title ai-title">KEILA AI</div><div class="ai-subtitle">AI COMPUTE • DIGITAL INFRASTRUCTURE</div></div><div class="live-pill"><span></span> LIVE</div></div>\n<section class="subscription-hero"><img src="https://cdn.sanity.io/images/2iccs2ie/production/55b5988ae4983b58015c2b41ebbd17daf2c332b9-2048x1152.jpg" alt="Hut 8 Vega industrial data centre"><div class="subscription-hero-copy"><span>KEILA AI INFRASTRUCTURE</span><h2>Choose your AI subscription</h2><p>Explore subscription plans supported by real-world computing and mining infrastructure.</p></div></section>\n<section class="live-panel"><div class="section-heading"><b>Real Infrastructure</b><span class="online">PHOTO GALLERY</span></div><div class="infrastructure-gallery"><figure><img src="https://cdn.zeebiz.com/sites/default/files/2024/11/19/332169-photo-1541185933-ef5d8ed016c2.jpg?im=FitAndFill%3D%281200%2C900%29" alt="Falcon 9 rocket launch"><figcaption>Rocket technology</figcaption></figure><figure><img src="https://cdn.sanity.io/images/2iccs2ie/production/55b5988ae4983b58015c2b41ebbd17daf2c332b9-2048x1152.jpg" alt="Hut 8 data centre exterior"><figcaption>Industrial data centre</figcaption></figure><figure><img src="https://cdn.sanity.io/images/2iccs2ie/production/b5351a2b3e8081368c6a86952efa7eeef93a51ab-2048x1364.jpg" alt="Hut 8 ASIC machines"><figcaption>Hut 8 mining machines</figcaption></figure></div></section>\n<section class="machine-section"><div class="section-heading"><b>AI Subscription Plans</b><span class="muted">Choose a plan</span></div><p class="subscription-intro">Review each subscription amount, duration and displayed income before selecting your plan.</p><div class="grid subscription-grid">\n{% for code,p in plans.items() %}\n<div class="card machine-card subscription-card">\n<div class="machine-photo"><img src="{% if loop.index0 % 3 == 0 %}https://cdn.sanity.io/images/2iccs2ie/production/b5351a2b3e8081368c6a86952efa7eeef93a51ab-2048x1364.jpg{% elif loop.index0 % 3 == 1 %}https://cdn.sanity.io/images/2iccs2ie/production/55b5988ae4983b58015c2b41ebbd17daf2c332b9-2048x1152.jpg{% else %}https://cdn.zeebiz.com/sites/default/files/2024/11/19/332169-photo-1541185933-ef5d8ed016c2.jpg?im=FitAndFill%3D%281200%2C900%29{% endif %}" alt="Real infrastructure supporting {{code}} subscription"></div>\n<div class="subscription-tag">AI SUBSCRIPTION</div><h2>{{code}}</h2><div class="muted">{{p.series}}</div>\n<div class="subscription-price-label">Subscription amount</div><div class="value">UGX {{\'{:,.0f}\'.format(p.price)}}</div>\n<div class="subscription-details"><span>Duration</span><b>{{p.days}} days</b><span>Daily income</span><b>UGX {{\'{:,.0f}\'.format(p.daily)}}</b><span>Total income</span><b>UGX {{\'{:,.0f}\'.format(p.total)}}</b></div>\n<a class="button" style="display:block;text-align:center" href="/product?p={{code}}">View subscription</a>\n</div>{% endfor %}</div></section>\n<section class="how-ai"><h2>How subscriptions work</h2><div class="how-row"><b>01</b><span>Select a plan</span><b>02</b><span>Review details</span><b>03</b><span>Confirm activation</span></div></section>\n{% endblock %}\n', 'invite.html': '{% extends \'base.html\' %}{% block content %}<div class="title">Invite</div><div class="section"><div class="muted">Your invitation code</div><div class="value">{{user.invite_code}}</div><p>Share this registration link:</p><div class="field"><input id="inviteLink" value="{{link}}" readonly><button type="button" class="button" style="width:auto;margin:0" onclick="navigator.clipboard.writeText(document.getElementById(\'inviteLink\').value)">Copy</button></div></div>{% endblock %}\n', 'login.html': '{% extends \'base.html\' %}{% block content %}\n<div class="title">Welcome</div>\n<form method="post">\n  <div class="field"><svg viewBox="0 0 24 24" role="img" aria-label="Phone"><rect x="5" y="2.75" width="14" height="18.5" rx="2.4"/><path d="M9 6.5h6M10 18h4"/></svg><input name="phone" type="tel" autocomplete="tel" placeholder="Phone Number" aria-label="Phone Number" required></div>\n  <div class="field"><svg viewBox="0 0 24 24" role="img" aria-label="Password"><rect x="4" y="10" width="16" height="11" rx="2.2"/><path d="M7.5 10V7a4.5 4.5 0 0 1 9 0v3M12 14v3"/></svg><input type="password" name="password" autocomplete="current-password" placeholder="Login Password" aria-label="Login Password" required></div>\n  <button class="button" type="submit">Login</button>\n</form>\n<div class="linkrow"><a href="/register">‹ Register</a><a href="/reset">Forgot your password?</a></div>\n{% endblock %}', 'manager.html': '{% extends \'base.html\' %}\n{% block content %}\n\n<style>\n.manager-wrap{max-width:560px;margin:20px auto}\n.manager-title{font-size:25px;font-weight:900;margin-bottom:6px}\n.manager-sub{opacity:.72;margin-bottom:20px;line-height:1.5}\n\n.manager-card{\n    background:#071426;\n    border:1px solid #29415f;\n    border-radius:20px;\n    padding:18px;\n    margin-bottom:13px;\n}\n\n.manager-head{\n    display:flex;\n    align-items:center;\n    gap:15px;\n}\n\n.manager-avatar{\n    width:64px;\n    height:64px;\n    border-radius:50%;\n    display:flex;\n    align-items:center;\n    justify-content:center;\n    background:linear-gradient(145deg,#162f50,#081321);\n    border:2px solid #1683ff;\n    font-size:32px;\n    flex:none;\n}\n\n.manager-name{\n    font-size:20px;\n    font-weight:900;\n}\n\n.manager-role{\n    font-size:13px;\n    opacity:.68;\n    margin-top:4px;\n}\n\n.choose-btn,\n.support-btn{\n    display:block;\n    width:100%;\n    box-sizing:border-box;\n    border:0;\n    border-radius:13px;\n    padding:14px;\n    margin-top:15px;\n    text-align:center;\n    text-decoration:none;\n    font-weight:900;\n    font-size:15px;\n}\n\n.choose-btn{\n    background:#1683ff;\n    color:#fff;\n}\n\n.support-btn{\n    background:#25D366;\n    color:#fff;\n}\n\n.manager-note{\n    font-size:13px;\n    opacity:.65;\n    margin-top:12px;\n    line-height:1.5;\n}\n</style>\n\n<div class="manager-wrap">\n\n<div class="manager-title">My Manager</div>\n\n{% if assigned %}\n\n<div class="manager-sub">\nYour manager is permanently assigned. Contact Keila Support whenever you need help.\n</div>\n\n<div class="manager-card">\n    <div class="manager-head">\n        <div class="manager-avatar">{{ assigned.avatar }}</div>\n        <div>\n            <div class="manager-name">{{ assigned.name }}</div>\n            <div class="manager-role">{{ assigned.role }}</div>\n        </div>\n    </div>\n\n    <a class="support-btn"\n       href="/manager/chat/{{ assigned.id }}">\n        Email Keila Support\n    </a>\n\n    <div class="manager-note">\n        For assistance, contact the Keila support team at keilasupportai@gmail.com.\n    </div>\n</div>\n\n{% else %}\n\n<div class="manager-sub">\nChoose your account manager.\n</div>\n\n{% for manager in managers %}\n\n<div class="manager-card">\n    <div class="manager-head">\n        <div class="manager-avatar">{{ manager.avatar }}</div>\n\n        <div>\n            <div class="manager-name">{{ manager.name }}</div>\n            <div class="manager-role">{{ manager.role }}</div>\n        </div>\n    </div>\n\n    <form method="post" action="/manager">\n        <input type="hidden"\n               name="manager_id"\n               value="{{ manager.id }}">\n\n        <button class="choose-btn" type="submit">\n            Choose {{ manager.name }}\n        </button>\n    </form>\n</div>\n\n{% endfor %}\n\n{% endif %}\n\n</div>\n{% endblock %}\n', 'my.html': '{% extends \'base.html\' %}{% block content %}<div class="top"><div><div class="welcome">WELCOME TO KEILA AI</div><div class="phone">{{user.phone}}</div></div><div class="vip"><div class="vip-circle"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 2 2.8 6 6.6.8-4.8 4.6 1.2 6.5L12 16.7l-5.8 3.2 1.2-6.5-4.8-4.6L9.2 8z"/></svg></div><div class="vip-label">★ VIP 0</div></div></div><div class="wallet"><div><div class="muted">Wallet</div><div class="value">UGX {{\'%.2f\'|format(user.wallet)}}</div></div><div><div class="muted">Balance</div><div class="value">UGX {{\'%.2f\'|format(user.balance)}}</div></div></div><div class="services keila-services"><a class="service" href="/deposit"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M12 8v8m-3-3 3 3 3-3M7 9h.01M17 15h.01"/></svg></span><span>Deposit</span></a><a class="service" href="/withdraw"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M12 16V8m-3 3 3-3 3 3M7 15h.01M17 9h.01"/></svg></span><span>Withdraw</span></a><a class="service" href="/card"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h4"/></svg></span><span>Card</span></a><a class="service" href="/bills"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6M9 16h3"/></svg></span><span>Bill</span></a><a class="service" href="/invite"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M17 8h5m-2.5-2.5v5"/></svg></span><span>Invite</span></a><a class="service" href="/my-team"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="8" r="3"/><path d="M2 20a7 7 0 0 1 14 0M16 5a3 3 0 0 1 0 6m2 3a5 5 0 0 1 4 5"/></svg></span><span>My team</span></a><a class="service" href="/vip-tasks"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 2 2.8 6 6.6.8-4.8 4.6 1.2 6.5L12 16.7l-5.8 3.2 1.2-6.5-4.8-4.6L9.2 8z"/></svg></span><span>VIP Task</span></a><a class="service" href="/reward"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="9" width="18" height="12" rx="2"/><path d="M12 9v12M3 13h18M12 9H7.5a2.5 2.5 0 1 1 2.5-2.5V9zm0 0h4.5A2.5 2.5 0 1 0 14 6.5V9z"/></svg></span><span>Reward</span></a><a class="service" href="/gift-code"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="9" width="18" height="12" rx="2"/><path d="M12 9v12M3 13h18M5 5h14v4H5z"/></svg></span><span>Gift code</span></a><a class="service" href="/raffle"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M8 5v14m8-14v14M11 9h2m-2 6h2"/></svg></span><span>Raffle</span></a><a class="service" href="/download"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 20h16"/></svg></span><span>Download App</span></a><a class="service" href="/manager"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20v-1a8 8 0 0 1 16 0v1M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z"/></svg></span><span>Manager</span></a><a class="service" href="/account"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.5 2.6-1.7-.6a8 8 0 0 1-1.7 1l-.3 1.8h-3l-.3-1.8a8 8 0 0 1-1.7-1l-1.7.6-1.5-2.6 1.4-1.1a7 7 0 0 1 0-2l-1.4-1.1 1.5-2.6 1.7.6a8 8 0 0 1 1.7-1l.3-1.8h3l.3 1.8a8 8 0 0 1 1.7 1l1.7-.6 1.5 2.6-1.4 1.1a7 7 0 0 1 0 2z"/></svg></span><span>Settings</span></a></div><div class="section"><div class="muted">Keila A1 Cryptocurrency Purchase Share</div><div class="value">0.00</div></div><div class="section"><div class="muted">Last month\'s salary</div><div class="value">UGX {{\'{:,.0f}\'.format(last_salary)}}</div><form method="post" action="/my/claim-salary"><button class="action">Get last month\'s salary</button></form></div><div class="section"><div class="grid"><div><div class="muted">Invited last month</div><div class="value">{{invited_last_month}}</div></div><div><div class="muted">Invited this month</div><div class="value">{{invited_this_month}}</div></div></div><form method="post" action="/my/claim-reward"><button class="action">Get last month\'s reward</button></form><table class="table"><tr><th>Invite</th><th>Reward</th></tr><tr><td>6</td><td>UGX 45,000</td></tr><tr><td>15</td><td>UGX 98,000</td></tr><tr><td>30</td><td>UGX 150,000</td></tr><tr><td>60</td><td>UGX 275,000</td></tr><tr><td>100</td><td>UGX 50,000</td></tr><tr><td>120</td><td>UGX 750,000</td></tr></table></div><div class="linkrow"><a href="/logout">Logout</a></div>{% endblock %}\n', 'nav.html': '<nav class="bottom" aria-label="Main navigation">\n<a href="/home" class="{% if active==\'Home\' %}active{% endif %}" aria-label="Home">\n<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-6v-7h-4v7H4a1 1 0 0 1-1-1z"/></svg><span>Home</span></a>\n<a href="/raffle" class="{% if active==\'Raffle\' %}active{% endif %}" aria-label="Raffle">\n<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M8 5v14M16 5v14M11 9h2M11 15h2"/></svg><span>Raffle</span></a>\n<a href="/support" class="{% if active==\'chats\' %}active{% endif %}" aria-label="Chats">\n<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5 9 9 0 0 1-4-.9L3 21l1.9-5.5a9 9 0 0 1-.9-4A8.5 8.5 0 0 1 12.5 3H13a8.5 8.5 0 0 1 8 8z"/></svg><span>Chats</span></a>\n<a href="/invest" class="{% if active==\'AI\' %}active{% endif %}" aria-label="AI">\n<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="5" width="14" height="14" rx="3"/><path d="M9 9h6v6H9zM9 1v4m6-4v4M9 19v4m6-4v4M1 9h4m-4 6h4m14-6h4m-4 6h4"/></svg><span>AI</span></a>\n<a href="/income" class="{% if active==\'Income\' %}active{% endif %}" aria-label="Income">\n<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 17 9 11l4 4 8-9"/><path d="M15 6h6v6"/></svg><span>Income</span></a>\n<a href="/my" class="{% if active==\'My\' %}active{% endif %}" aria-label="My account">\n<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg><span>My</span></a>\n{% if user is defined and user and user["is_admin"] %}\n<a href="/admin" class="{% if active==\'Admin\' %}active{% endif %}" aria-label="Admin">\n<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.5 2.6-1.7-.6a8 8 0 0 1-1.7 1l-.3 1.8h-3l-.3-1.8a8 8 0 0 1-1.7-1l-1.7.6-1.5-2.6 1.4-1.1a7 7 0 0 1 0-2l-1.4-1.1 1.5-2.6 1.7.6a8 8 0 0 1 1.7-1l.3-1.8h3l.3 1.8a8 8 0 0 1 1.7 1l1.7-.6 1.5 2.6-1.4 1.1a7 7 0 0 1 0 2z"/></svg><span>Admin</span></a>\n{% endif %}\n</nav>\n', 'product.html': '{% extends \'base.html\' %}{% block content %}<div class="title">{{code}}</div><div class="section"><h2>{{code}} AI Machine</h2><p>Amount required: <b>UGX {{\'{:,.0f}\'.format(plan.price)}}</b></p><p>Duration: {{plan.days}} days</p><p>Daily income: UGX {{\'{:,.0f}\'.format(plan.daily)}}</p><p>Total income: UGX {{\'{:,.0f}\'.format(plan.total)}}</p><form method="post"><button class="button primary">Confirm to invest</button></form></div>{% endblock %}\n', 'raffle.html': '{% extends \'base.html\' %}\n{% block content %}\n<style>\n.promo-head{text-align:center;margin:8px 0 20px}.promo-head h1{font-size:32px;margin:0;color:#00baff}.promo-head p{color:#aaa;margin:9px 0 0;line-height:1.45}.chance-bar{border:1px solid #008dcc;border-radius:18px;background:rgba(0,0,0,.58);padding:16px;text-align:center;margin-bottom:18px}.chance-number{font-size:30px;color:#00d5ff;font-weight:bold}.chance-note{color:#aaa;font-size:13px;margin-top:4px}.reveal-panel{border:1px solid #008dcc;border-radius:22px;background:rgba(0,0,0,.55);padding:16px;box-shadow:0 0 18px rgba(0,190,255,.08)}.reveal-title{text-align:center;color:#fff;font-size:18px;font-weight:bold;margin-bottom:14px}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.promo-card{position:relative;min-height:135px;border:1px solid #00aee8;border-radius:18px;background:linear-gradient(145deg,#071b25,#000);box-shadow:0 0 13px rgba(0,190,255,.12);display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden}.promo-card::before{content:"";position:absolute;inset:-60%;background:linear-gradient(115deg,transparent 44%,rgba(0,205,255,.18) 50%,transparent 56%);animation:cardSweep 1.1s linear infinite}.card-symbol{position:relative;font-size:38px;color:#00c8ff}.card-name{position:relative;color:#fff;font-weight:bold;font-size:13px;margin-top:8px}.card-hint{position:relative;color:#8c9aa0;font-size:10px;margin-top:5px}.card-reward{position:relative;color:#00d5ff;font-size:13px;font-weight:bold;margin-top:7px}.selected-card{border-color:#70ffad;box-shadow:0 0 20px rgba(80,255,160,.3)}.selected-card .card-reward{color:#70ffad}.selected-result{margin-top:16px;border:1px solid #70ffad;border-radius:15px;padding:15px;text-align:center;color:#ddd}.selected-result b{display:block;color:#70ffad;font-size:20px;margin-top:6px}.reveal-form{text-align:center;margin-top:16px}.reveal-btn{width:100%;min-height:56px;border:1px solid #00c8ff;border-radius:15px;background:#002333;color:#00d5ff;font-weight:bold;font-size:17px}.history{margin-top:20px;border:1px solid #123c50;border-radius:20px;padding:16px;background:rgba(0,0,0,.45)}.history h2{color:#00baff;font-size:20px;margin:0 0 10px}.history-row{display:flex;justify-content:space-between;gap:10px;border-bottom:1px solid #123;padding:10px 0;color:#ccc}.history-row:last-child{border-bottom:0}.history-row b{color:#70ffad}.info{margin-top:16px;color:#aaa;font-size:12px;line-height:1.5;text-align:center}@keyframes cardSweep{0%{transform:translateX(-20%) rotate(10deg)}100%{transform:translateX(20%) rotate(10deg)}}@media(max-width:380px){.cards{gap:7px}.promo-card{min-height:120px}.card-symbol{font-size:31px}}\n</style>\n<div class="promo-head"><h1>Reward Cards</h1><p>Your machine purchase unlocks promotional reveals. Rewards are assigned in advance; the cards are a visual reveal.</p></div>\n<div class="chance-bar"><div class="chance-number">{{ chances|length }}</div><div class="chance-note">PROMOTIONAL REVEAL CHANCE{{ \'\' if chances|length == 1 else \'S\' }} AVAILABLE</div></div>\n{% if revealed %}\n<div class="reveal-panel">\n  <div class="reveal-title">All cards revealed</div>\n  <div class="cards revealed-cards">\n    {% set shown_rewards=[(\'CASH\',1000),(\'CASH\',3000),(\'CASH\',5000),(\'CASH\',10000),(\'CASH\',40000),(\'CASH\',50000),(\'CASH\',100000),(\'CASH\',3000),(\'DS4\',0)] %}\n    {% for r in shown_rewards %}\n    <div class="promo-card {% if r[0]==revealed.reward_type and ((r[0]==\'DS4\') or (r[1]==revealed.reward_amount)) %}selected-card{% endif %}">\n      <div class="card-symbol">◆</div><div class="card-name">CARD {{loop.index}}</div>\n      <div class="card-reward">{% if r[0]==\'DS4\' %}DS4 MACHINE{% else %}UGX {{\'{:,.0f}\'.format(r[1])}}{% endif %}</div>\n    </div>\n    {% endfor %}\n  </div>\n  <div class="selected-result">YOUR ASSIGNED PROMOTION: <b>{% if revealed.reward_type==\'DS4\' %}DS4 AI MACHINE{% else %}UGX {{\'{:,.0f}\'.format(revealed.reward_amount)}}{% endif %}</b></div>\n</div>\n{% elif chances %}\n<div class="reveal-panel">\n  <div class="reveal-title">Cards are changing every second</div>\n  <div class="cards" id="cards">\n    {% for n in range(1,10) %}\n    <div class="promo-card"><div class="card-symbol">◆</div><div class="card-name">CARD {{n}}</div><div class="card-hint">READY</div></div>\n    {% endfor %}\n  </div>\n  <form class="reveal-form" method="post" action="{{ url_for(\'reveal_promo\', chance_id=chances[0].id) }}">\n    <button class="reveal-btn" type="submit">REVEAL ALL CARDS</button>\n  </form>\n  <div class="info">The promotional reward is predetermined before the reveal. Reveal displays the complete card set and your assigned result.</div>\n</div>\n{% else %}\n<div class="chance-bar"><div style="color:#70ffad;font-weight:bold">✓ No promotional reveals waiting</div><div class="chance-note">Purchase an AI machine to unlock your next promotional reveal.</div></div>\n{% endif %}\n{% if history %}<div class="history"><h2>Recent Promotional Rewards</h2>{% for h in history %}<div class="history-row"><span>{{h.reward_type == \'DS4\' and \'DS4 AI Machine\' or \'Cash reward\'}}</span><b>{% if h.reward_type == \'DS4\' %}AWARDED{% else %}UGX {{\'{:,.0f}\'.format(h.reward_amount)}}{% endif %}</b></div>{% endfor %}</div>{% endif %}\n<script>\n(function(){\n const cards=[...document.querySelectorAll(\'#cards .promo-card\')];\n if(!cards.length)return;\n const symbols=[\'◆\',\'◇\',\'⬢\',\'✦\',\'▣\',\'⬡\',\'✧\',\'◈\',\'♢\'];\n let offset=0;\n setInterval(()=>{offset=(offset+1)%symbols.length;cards.forEach((c,i)=>{const s=c.querySelector(\'.card-symbol\');s.textContent=symbols[(i+offset)%symbols.length]});},1000);\n})();\n</script>\n{% endblock %}\n', 'register.html': '{% extends \'base.html\' %}{% block content %}\n<div class="title">Welcome</div>\n<form method="post">\n  <div class="field"><svg viewBox="0 0 24 24" role="img" aria-label="Phone"><rect x="5" y="2.75" width="14" height="18.5" rx="2.4"/><path d="M9 6.5h6M10 18h4"/></svg><input name="phone" type="tel" autocomplete="tel" placeholder="Phone Number" aria-label="Phone Number" required></div>\n  <div class="field"><svg viewBox="0 0 24 24" role="img" aria-label="Password"><rect x="4" y="10" width="16" height="11" rx="2.2"/><path d="M7.5 10V7a4.5 4.5 0 0 1 9 0v3M12 14v3"/></svg><input type="password" name="password" autocomplete="new-password" placeholder="Set Password" aria-label="Set Password" required></div>\n  <div class="field"><svg viewBox="0 0 24 24" role="img" aria-label="Confirm password"><rect x="4" y="10" width="16" height="11" rx="2.2"/><path d="M7.5 10V7a4.5 4.5 0 0 1 9 0v3M8.5 15.5l2.2 2.2 4.8-5"/></svg><input type="password" name="confirm" autocomplete="new-password" placeholder="Confirm Password" aria-label="Confirm Password" required></div>\n  <div class="field"><svg viewBox="0 0 24 24" role="img" aria-label="Verification code"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M7 9h.01M12 9h.01M17 9h.01M7 14h.01M12 14h.01M17 14h.01"/></svg><input name="captcha_input" placeholder="Verification code" aria-label="Verification code" required><span style="background:#fff;color:#2870d0;padding:9px 14px;border-radius:8px;font-size:22px;font-weight:bold">{{real_captcha}}</span></div>\n  <input type="hidden" name="real_captcha" value="{{real_captcha}}">\n  <div class="field"><svg viewBox="0 0 24 24" role="img" aria-label="Invitation code"><circle cx="9" cy="8" r="4"/><path d="M2.5 21a6.5 6.5 0 0 1 13 0M17 8h5M19.5 5.5v5"/></svg><input name="invite" value="{{invite}}" placeholder="Invitation Code" aria-label="Invitation Code"></div>\n  <button class="button" type="submit">Register</button>\n</form>\n<div class="linkrow"><a href="/login">‹ Login</a></div>\n{% endblock %}', 'reset.html': '{% extends \'base.html\' %}{% block content %}<div class="title">Reset Password</div><p class="muted" style="text-align:center;font-size:18px">Send your registered details to the manager for verification.</p><form method="post"><div class="field">▯&nbsp;&nbsp;<input name="phone" placeholder="Registered Phone Number" required></div><div class="field">♙&nbsp;&nbsp;<input name="name" placeholder="Your Name (optional)"></div><div class="field" style="min-height:130px">⚿&nbsp;&nbsp;<textarea name="message" placeholder="I forgot my login password. Please help me reset it." required></textarea></div><button class="button" type="submit">Send to my manager</button></form><div class="linkrow"><a href="/login">‹ Back to Login</a></div>{% endblock %}\n', 'reward.html': '{% extends \'base.html\' %}{% block content %}<div class="title">Reward</div><div class="section"><table class="table"><tr><th>Invite</th><th>Reward</th></tr>{% for req,amt in rewards|sort(attribute=0) %}<tr><td>{{req}}</td><td>UGX {{\'{:,.0f}\'.format(amt)}}</td></tr>{% endfor %}</table><form method="post" action="/my/claim-reward"><button class="button">Get last month\'s reward</button></form></div>{% endblock %}\n', 'settings.html': '{% extends \'base.html\' %}{% block content %}<div class="title">Settings</div><form method="post"><div class="section"><h2>Profile</h2><label>Display name</label><div class="field"><input name="display_name" value="{{user.display_name}}"></div><p class="muted">Phone: {{user.phone}}</p></div><div class="section"><h2>Payout details</h2><div class="field"><input name="mtn_number" value="{{user.mtn_number}}" placeholder="MTN Uganda number"></div><div class="field"><input name="airtel_number" value="{{user.airtel_number}}" placeholder="Airtel Uganda number"></div><div class="field"><input name="usdt_wallet" value="{{user.usdt_wallet}}" placeholder="USDT TRC20 address"></div></div><div class="section"><h2>Notifications</h2><label><input type="checkbox" name="notifications" {% if user.notifications_enabled %}checked{% endif %} style="width:auto"> Push & in-app notifications</label></div><button class="button primary">Save changes</button></form>{% endblock %}\n', 'simple.html': '{% extends \'base.html\' %}{% block content %}<div class="title">{{title}}</div><div class="section">{{content|safe}}</div>{% endblock %}\n', 'support.html': '{% extends \'base.html\' %}\n{% block content %}\n<style>\n.chat-page{max-width:760px;margin:0 auto;padding-bottom:8px}\n.chat-top{display:flex;align-items:center;gap:12px;padding:13px 14px;border:1px solid #123b50;border-radius:17px;background:linear-gradient(135deg,rgba(0,186,255,.13),rgba(0,0,0,.92));box-shadow:0 0 18px rgba(0,186,255,.08)}\n.chat-brand-icon{width:45px;height:45px;flex:0 0 45px;border-radius:14px;display:grid;place-items:center;background:rgba(0,186,255,.12);border:1px solid rgba(0,186,255,.42);color:#00baff}\n.chat-brand-icon svg{width:25px;height:25px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}\n.chat-brand-copy{min-width:0;flex:1}\n.chat-brand-copy h1{font-size:20px;line-height:1.2;margin:0 0 5px;color:#fff}\n.chat-brand-copy p{font-family:Arial,sans-serif;font-size:12px;line-height:1.4;color:#aab9c2;margin:0}\n.chat-online{display:flex;align-items:center;gap:6px;color:#8df0b1;font:600 10px Arial,sans-serif;white-space:nowrap}\n.chat-online i{width:7px;height:7px;border-radius:50%;background:#35dc78;box-shadow:0 0 8px #35dc78}\n.chat-notice{margin:12px 0;padding:11px 13px;border:1px solid #173849;border-radius:12px;background:rgba(0,25,37,.7);color:#b8c8d0;font:12px/1.55 Arial,sans-serif}\n.chat-notice strong{color:#00c8ff}\n.chat-history{display:flex;flex-direction:column;gap:12px;padding:14px 2px 16px;min-height:210px}\n.chat-empty{margin:auto;text-align:center;padding:24px 12px;color:#9eafb9;font:13px/1.6 Arial,sans-serif}\n.chat-empty-icon{width:54px;height:54px;margin:0 auto 10px;border-radius:18px;border:1px solid #15516a;background:rgba(0,186,255,.08);display:grid;place-items:center;color:#00baff}\n.chat-empty-icon svg{width:28px;height:28px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}\n.chat-empty strong{display:block;color:#fff;font-size:15px;margin-bottom:4px}\n.chat-row{display:flex;width:100%}\n.chat-row.user{justify-content:flex-end}\n.chat-row.manager{justify-content:flex-start}\n.chat-bubble{max-width:86%;padding:11px 13px;border-radius:15px;border:1px solid #164052;background:#07141b;box-shadow:0 3px 12px rgba(0,0,0,.18)}\n.chat-row.user .chat-bubble{background:linear-gradient(145deg,#06394b,#052331);border-color:#087da0;border-bottom-right-radius:5px}\n.chat-row.manager .chat-bubble{border-bottom-left-radius:5px}\n.chat-sender{display:flex;align-items:center;gap:6px;margin-bottom:6px;color:#00c8ff;font:700 10px Arial,sans-serif;letter-spacing:.5px;text-transform:uppercase}\n.chat-sender svg{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}\n.chat-message{color:#eef5f8;font:13px/1.55 Arial,sans-serif;overflow-wrap:anywhere;white-space:pre-wrap}\n.chat-time{display:block;margin-top:7px;text-align:right;color:#8297a2;font:10px Arial,sans-serif}\n.chat-compose{position:sticky;bottom:70px;margin-top:4px;padding:11px;border:1px solid #164154;border-radius:16px;background:rgba(0,8,13,.97);box-shadow:0 0 20px rgba(0,0,0,.4);z-index:5}\n.chat-compose label{display:block;margin:0 0 8px;color:#c8d8df;font:600 12px Arial,sans-serif}\n.chat-compose-row{display:flex;align-items:flex-end;gap:8px}\n.chat-compose textarea{flex:1;min-width:0;min-height:44px;max-height:120px;resize:vertical;padding:12px;border:1px solid #245064;border-radius:12px;background:#030b10;color:#fff;font:13px/1.45 Arial,sans-serif;outline:none}\n.chat-compose textarea:focus{border-color:#00baff;box-shadow:0 0 0 2px rgba(0,186,255,.12)}\n.chat-compose textarea::placeholder{color:#718691}\n.chat-send{min-height:44px;min-width:48px;padding:0 13px;border:1px solid #00baff;border-radius:12px;background:linear-gradient(135deg,#00baff,#087fae);color:#001018;font:700 12px Arial,sans-serif;display:flex;align-items:center;justify-content:center;gap:6px;cursor:pointer}\n.chat-send svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}\n.chat-footnote{text-align:center;color:#718691;font:10px/1.5 Arial,sans-serif;margin:8px 3px 0}\n@media(max-width:480px){.chat-top{padding:11px}.chat-brand-copy h1{font-size:18px}.chat-online{font-size:9px}.chat-bubble{max-width:91%}.chat-compose{bottom:68px;padding:9px}.chat-send{min-width:44px;padding:0 10px}}\n</style>\n\n<div class="chat-page">\n  <header class="chat-top">\n    <div class="chat-brand-icon" aria-hidden="true">\n      <svg viewBox="0 0 24 24"><path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5 9 9 0 0 1-4-.9L3 21l1.9-5.5a9 9 0 0 1-.9-4A8.5 8.5 0 0 1 12.5 3H13a8.5 8.5 0 0 1 8 8z"/><path d="M8 12h8M8 9h5"/></svg>\n    </div>\n    <div class="chat-brand-copy">\n      <h1>KEILA Support</h1>\n      <p>Questions or need help? Send our team a message.</p>\n    </div>\n    <div class="chat-online"><i></i> SUPPORT</div>\n  </header>\n\n  <div class="chat-notice">\n    <strong>Welcome to KEILA Support.</strong> Write your question clearly and our team can reply in this conversation. Keep your password and private payment details to yourself.\n  </div>\n\n  <section class="chat-history" aria-label="Support conversation">\n    {% for m in messages %}\n      {% set is_user = m.sender == \'USER\' %}\n      <div class="chat-row {{ \'user\' if is_user else \'manager\' }}">\n        <article class="chat-bubble">\n          <div class="chat-sender">\n            {% if is_user %}\n              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>\n              You\n            {% else %}\n              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 4 7v5c0 5 3.4 8 8 9 4.6-1 8-4 8-9V7z"/><path d="m9 12 2 2 4-4"/></svg>\n              KEILA Support\n            {% endif %}\n          </div>\n          <div class="chat-message">{{ m.message }}</div>\n          <time class="chat-time">{{ m.created_at }}</time>\n        </article>\n      </div>\n    {% else %}\n      <div class="chat-empty">\n        <div class="chat-empty-icon">\n          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5 9 9 0 0 1-4-.9L3 21l1.9-5.5a9 9 0 0 1-.9-4A8.5 8.5 0 0 1 12.5 3H13a8.5 8.5 0 0 1 8 8z"/><path d="M8 12h8M8 9h5"/></svg>\n        </div>\n        <strong>Your conversation starts here</strong>\n        Send KEILA Support a message and your conversation history will appear here.\n      </div>\n    {% endfor %}\n  </section>\n\n  <form class="chat-compose" method="post" action="{{ url_for(\'support\') }}">\n    <label for="supportMessage">Write a message</label>\n    <div class="chat-compose-row">\n      <textarea id="supportMessage" name="message" rows="2" maxlength="2000" placeholder="Type your message to KEILA Support..." required></textarea>\n      <button class="chat-send" type="submit" aria-label="Send message">\n        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/></svg>\n        <span>Send</span>\n      </button>\n    </div>\n    <p class="chat-footnote">Never share your password, PIN or one-time verification code.</p>\n  </form>\n</div>\n{% endblock %}\n', 'team.html': '{% extends \'base.html\' %}{% block content %}\n<div class="title">My Team</div>\n\n<div class="section">\n{% for r in rows %}\n<div class="section" style="margin-bottom:12px">\n  <div class="row">\n    <span><strong>{{r.phone}}</strong></span>\n    <span>{{r.created_at[:10]}}</span>\n  </div>\n\n  {% if r.machines %}\n    {% for m in r.machines %}\n    <div class="row" style="margin-top:8px">\n      <span>\n        <strong>{{m.code}}</strong><br>\n        <span class="muted">UGX {{\'{:,.0f}\'.format(m.price)}}</span>\n      </span>\n      <span style="text-align:right">\n        {{m.remaining_days}} days left<br>\n        <span class="muted">{{m.status}}</span>\n      </span>\n    </div>\n    {% endfor %}\n  {% else %}\n    <div class="muted" style="margin-top:8px">No machine purchased yet.</div>\n  {% endif %}\n</div>\n{% else %}\n<p class="muted">No deposited direct invites yet.</p>\n{% endfor %}\n</div>\n{% endblock %}', 'withdraw.html': '{% extends \'base.html\' %}\n{% block content %}\n<div class="withdraw-page">\n  <div class="page-head"><a class="back-btn" href="/my">←</a><h1>Withdraw</h1><div class="head-spacer"></div></div>\n\n  {% if pending_withdrawal %}\n  <section class="withdraw-card" style="margin-bottom:16px">\n    <h2>Withdraw Under Review</h2>\n    <p>Your withdrawal request has been submitted and is waiting for administrator approval.</p>\n    <div class="withdraw-summary">\n      <div><span>Withdrawal amount</span><b>UGX {{ \'{:,.2f}\'.format(pending_withdrawal.amount) }}</b></div>\n      <div><span>Status</span><b>{{ pending_withdrawal.status }}</b></div>\n      <div><span>Reference</span><b>{{ pending_withdrawal.reference }}</b></div>\n    </div>\n    <p class="helper">The reserved withdrawal amount will return to your balance if the request is rejected.</p>\n  </section>\n  {% endif %}\n\n  <section class="balance-card">\n    <div class="balance-label">Available balance</div>\n    <div class="balance-number">{{ \'{:,.2f}\'.format(user.balance) }}</div>\n  </section>\n\n  <form method="post" action="/withdraw" id="withdrawForm" class="withdraw-form">\n    <section class="withdraw-card">\n      <div class="form-label">Payout method</div>\n      <div class="method-grid">\n        <button type="button" class="method-btn active" data-method="MTN UG">MTN UG</button>\n        <button type="button" class="method-btn" data-method="Airtel UG">Airtel UG</button>\n        <button type="button" class="method-btn" data-method="USDT TRC20">USDT TRC20</button>\n      </div>\n      <input type="hidden" name="method" id="method" value="MTN UG">\n\n      <div class="form-label amount-label">Amount (UGX)</div>\n      <div class="amount-input"><input id="amount" name="amount" type="number" min="5000" step="1" placeholder="5000" required inputmode="numeric"></div>\n      <div class="helper">Minimum withdrawal is 5,000 UGX</div>\n\n      <div class="details-warning" id="detailsWarning">\n        <strong>Withdrawal details required</strong>\n        <span>Save your phone number and the name registered on that number or your USDT wallet before withdrawing.</span>\n        <a href="/card">Save my card details</a>\n      </div>\n\n      <div class="form-label destination-label">Destination</div>\n      <div class="amount-input"><input id="destination" name="destination" type="text" value="{{ user.mtn_number }}" placeholder="Saved payout destination" readonly></div>\n      <div class="helper" id="destinationHelp">Taken from your saved MTN details. Change it on the Card page.</div>\n\n      <div class="withdraw-summary">\n        <div><span>Amount (UGX)</span><b id="summaryAmount">0.00</b></div>\n        <div><span>Withdrawal fee (10%)</span><b class="fee" id="summaryFee">-0.00</b></div>\n        <div class="receive"><span>You receive</span><b id="summaryReceive">0.00</b></div>\n      </div>\n\n      <button class="button primary withdraw-submit" type="submit">WITHDRAW</button>\n    </section>\n  </form>\n\n  <section class="withdraw-note">\n    <b>Withdrawal processing</b>\n    <p>Your request is recorded as pending. An administrator must approve it before it is completed.</p>\n  </section>\n</div>\n<script>\n(function(){\n  const methods={\n    \'MTN UG\':{value:{{ user.mtn_number|tojson }},help:\'Taken from your saved MTN details. Change it on the Card page.\',placeholder:\'Saved MTN number\'},\n    \'Airtel UG\':{value:{{ user.airtel_number|tojson }},help:\'Taken from your saved Airtel details. Change it on the Card page.\',placeholder:\'Saved Airtel number\'},\n    \'USDT TRC20\':{value:{{ user.usdt_wallet|tojson }},help:\'Taken from your saved USDT TRC20 wallet. Change it on the Card page.\',placeholder:\'Saved USDT TRC20 wallet\'}\n  };\n  const methodInput=document.getElementById(\'method\'), dest=document.getElementById(\'destination\'), help=document.getElementById(\'destinationHelp\'), warning=document.getElementById(\'detailsWarning\'), amount=document.getElementById(\'amount\');\n  document.querySelectorAll(\'.method-btn\').forEach(btn=>btn.addEventListener(\'click\',()=>{\n    document.querySelectorAll(\'.method-btn\').forEach(b=>b.classList.remove(\'active\')); btn.classList.add(\'active\');\n    const m=btn.dataset.method, data=methods[m]; methodInput.value=m; dest.value=data.value||\'\'; dest.placeholder=data.placeholder; help.textContent=data.help; warning.style.display=data.value?\'none\':\'block\';\n  }));\n  function update(){const a=Math.max(0,Number(amount.value)||0), fee=a*.10, receive=Math.max(0,a-fee); document.getElementById(\'summaryAmount\').textContent=a.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2}); document.getElementById(\'summaryFee\').textContent=\'-\'+fee.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2}); document.getElementById(\'summaryReceive\').textContent=receive.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});}\n  amount.addEventListener(\'input\',update); update();\n  document.getElementById(\'withdrawForm\').addEventListener(\'submit\',e=>{if(!dest.value.trim()){e.preventDefault(); warning.style.display=\'block\'; warning.scrollIntoView({behavior:\'smooth\',block:\'center\'});}});\n})();\n</script>\n{% endblock %}\n'}

SERVICE_WORKER = "const CACHE='keila-ai-v1';\nconst CORE=['/login','/static/css/keila.css','/static/server.jpg','/static/manifest.json'];\nself.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()));});\nself.addEventListener('activate',e=>{e.waitUntil(self.clients.claim());});\nself.addEventListener('fetch',e=>{\n  if(e.request.method!=='GET') return;\n  e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)));\n});\n"


BASE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB=os.path.join(BASE,"codex700.db")
app=Flask(__name__, template_folder=os.path.join(BASE,"templates"), static_folder=os.path.join(BASE,"static"), static_url_path="/static")
# Embed Jinja templates in the Worker bundle; Workers do not expose a normal project filesystem.
# Render loads the actual templates from the templates directory.
app.secret_key=os.environ.get("SECRET_KEY","change-this-before-production")

PLANS={
 "CX-1":{"series":"CX series","price":250000,"daily":20000,"days":30,"total":600000},
 "CXM-1":{"series":"CXM series","price":48000,"daily":9800,"days":20,"total":196000},
 "CXM-2":{"series":"CXM series","price":88000,"daily":20000,"days":25,"total":500000},
 "CX-2":{"series":"CX series","price":500000,"daily":40000,"days":30,"total":1200000},
 "BM-1":{"series":"BM series","price":1000000,"daily":85000,"days":30,"total":2550000},
 "BM-2":{"series":"BM series","price":2000000,"daily":180000,"days":30,"total":5400000},
 "DS-3":{"series":"DS series","price":3500000,"daily":320000,"days":30,"total":9600000},
 "DS-4":{"series":"DS series","price":5000000,"daily":500000,"days":30,"total":15000000},
 "CX-3":{"series":"CX series","price":7500000,"daily":700000,"days":30,"total":21000000},
 "CX-4":{"series":"CX series","price":10000000,"daily":950000,"days":30,"total":28500000},
 "BM-3":{"series":"BM series","price":15000000,"daily":1450000,"days":30,"total":43500000},
 "BM-4":{"series":"BM series","price":25000000,"daily":2450000,"days":30,"total":73500000},
 "DS-5":{"series":"DS series","price":50000000,"daily":5000000,"days":30,"total":150000000},
 "DS-6":{"series":"DS series","price":100000000,"daily":10000000,"days":30,"total":300000000},
}
REWARDS=[(120,750000),(100,500000),(60,275000),(30,150000),(15,98000),(6,45000)]



# KEILA_A1_A2_A6
PLANS.update({
    "A1": {
        "series": "AI series",
        "price": 50000,
        "daily": 208700.66 / 19,
        "days": 19,
        "total": 208700.66
    },
    "A2": {
        "series": "AI series",
        "price": 100000,
        "daily": 478000 / 19,
        "days": 19,
        "total": 478000
    },
    "A6": {
        "series": "AI series",
        "price": 1000000,
        "daily": 2500000 / 3,
        "days": 3,
        "total": 2500000
    },
})

def db():
    con=sqlite3.connect(DB,timeout=30)
    con.row_factory=sqlite3.Row
    con.execute("PRAGMA busy_timeout=30000")
    return con

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def month_start():
    n=datetime.now(timezone.utc)
    return n.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
def previous_month_start():
    n=month_start()
    return n.replace(year=n.year-1,month=12) if n.month==1 else n.replace(month=n.month-1)
def pw_hash(p): return hashlib.sha256(p.encode()).hexdigest()
def make_code(con):
    chars=string.ascii_uppercase+string.digits
    while True:
        code=''.join(secrets.choice(chars) for _ in range(8))
        if not con.execute("SELECT 1 FROM users WHERE invite_code=?",(code,)).fetchone(): return code

def init_db():
    con=db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,phone TEXT UNIQUE NOT NULL,password TEXT NOT NULL,invite_code TEXT UNIQUE NOT NULL,invited_by INTEGER,balance REAL NOT NULL DEFAULT 0,wallet REAL NOT NULL DEFAULT 0,points INTEGER NOT NULL DEFAULT 0,display_name TEXT NOT NULL DEFAULT '',mtn_number TEXT NOT NULL DEFAULT '',airtel_number TEXT NOT NULL DEFAULT '',usdt_wallet TEXT NOT NULL DEFAULT '',notifications_enabled INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL,is_admin INTEGER NOT NULL DEFAULT 0,salary_claimed_month TEXT,reward_claimed_month TEXT,manager_phone TEXT);
    CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER NOT NULL,kind TEXT NOT NULL,amount REAL NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'PENDING',reference TEXT,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,message TEXT NOT NULL,created_at TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS deposit_sessions(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER NOT NULL,amount REAL NOT NULL DEFAULT 0,payment_method TEXT,agent TEXT NOT NULL,expires_at TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'WAITING_PROOF',proof TEXT,payer_number TEXT,created_at TEXT NOT NULL);

    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER NOT NULL,code TEXT NOT NULL,name TEXT NOT NULL,price REAL NOT NULL,daily_income REAL NOT NULL DEFAULT 0,lock_days INTEGER NOT NULL DEFAULT 30,total_income REAL NOT NULL DEFAULT 0,purchased_at TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'ACTIVE');
    CREATE TABLE IF NOT EXISTS support_messages(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER NOT NULL,sender TEXT NOT NULL,message TEXT NOT NULL,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS raffle_tickets(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER NOT NULL,quantity INTEGER NOT NULL,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS reward_box_claims(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER NOT NULL,box_id INTEGER NOT NULL,amount REAL NOT NULL,created_at TEXT NOT NULL,UNIQUE(uid,box_id));
    CREATE TABLE IF NOT EXISTS promo_chances(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER NOT NULL,product_id INTEGER NOT NULL,reward_type TEXT NOT NULL,reward_amount REAL NOT NULL DEFAULT 0,reward_code TEXT,claimed INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL,claimed_at TEXT);
    CREATE TABLE IF NOT EXISTS password_requests(id INTEGER PRIMARY KEY AUTOINCREMENT,phone TEXT NOT NULL,name TEXT,message TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'PENDING',created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS gift_codes(code TEXT PRIMARY KEY,amount REAL NOT NULL,used_by INTEGER,used_at TEXT);
    CREATE TABLE IF NOT EXISTS mining_tools(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER NOT NULL,tool_name TEXT NOT NULL,points_cost INTEGER NOT NULL,rate REAL NOT NULL,capacity REAL NOT NULL DEFAULT 0,purchased_at TEXT NOT NULL,last_credit_at TEXT NOT NULL,earned REAL NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'ACTIVE');
    CREATE TABLE IF NOT EXISTS referral_point_awards(id INTEGER PRIMARY KEY AUTOINCREMENT,referrer_uid INTEGER NOT NULL,referred_uid INTEGER UNIQUE NOT NULL,points INTEGER NOT NULL DEFAULT 10,created_at TEXT NOT NULL);
    """)
    # Safe migrations for any copy that already has an older fresh DB.
    cols={r[1] for r in con.execute("PRAGMA table_info(users)").fetchall()}
    for col,typ in [("points","INTEGER NOT NULL DEFAULT 0"),("display_name","TEXT NOT NULL DEFAULT ''"),("mtn_number","TEXT NOT NULL DEFAULT ''"),("airtel_number","TEXT NOT NULL DEFAULT ''"),("usdt_wallet","TEXT NOT NULL DEFAULT ''"),("notifications_enabled","INTEGER NOT NULL DEFAULT 1"),("salary_claimed_month","TEXT"),("reward_claimed_month","TEXT"),("manager_phone","TEXT"),("is_blocked","INTEGER NOT NULL DEFAULT 0"),("last_seen","TEXT"),("announcement_seen_id","INTEGER NOT NULL DEFAULT 0")]:
        if col not in cols: con.execute(f"ALTER TABLE users ADD COLUMN {col} {typ}")

    gcols={r[1] for r in con.execute("PRAGMA table_info(gift_codes)").fetchall()}
    for col,typ in [("max_uses","INTEGER NOT NULL DEFAULT 1"),("enabled","INTEGER NOT NULL DEFAULT 1")]:
        if col not in gcols: con.execute(f"ALTER TABLE gift_codes ADD COLUMN {col} {typ}")

    con.executescript("""
    CREATE TABLE IF NOT EXISTS gift_code_claims(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT NOT NULL,
        uid INTEGER NOT NULL,
        claimed_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS managers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT UNIQUE NOT NULL,
        role TEXT NOT NULL DEFAULT 'KEILA Manager',
        avatar TEXT NOT NULL DEFAULT '👤',
        enabled INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS admin_activity(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        admin_uid INTEGER NOT NULL,
        action TEXT NOT NULL,
        details TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    INSERT OR IGNORE INTO managers(id,name,phone,role,avatar,enabled) VALUES
    (1,'Lucy','+256 740 062648','KEILA Manager','👩',1),
    (2,'Elrie','+256 789 590432','KEILA Manager','👩',1),
    (3,'Phubie','+256 749 942060','KEILA Manager','👩',1),
    (4,'Happy','+256 708 579380','KEILA Manager','👩',1),
    (5,'Imran','+256 724 018143','KEILA Manager','👨',1),
    (6,'Anna','+256 700 880252','KEILA Manager','👩',1);
    """)
    pcols={r[1] for r in con.execute("PRAGMA table_info(products)").fetchall()}
    for col,typ in [("last_income_at","TEXT"),("earned_income","REAL NOT NULL DEFAULT 0"),("earned_days","INTEGER NOT NULL DEFAULT 0")]:
        if col not in pcols: con.execute(f"ALTER TABLE products ADD COLUMN {col} {typ}")
    con.execute("UPDATE users SET is_admin=1 WHERE phone=?",("0758878297",))
    con.execute("UPDATE managers SET role=? WHERE role IN (?,?)",("Keila Manager","CODEX Manager","Codex Manager"))
    con.commit(); con.close()

def current_user():
    if "uid" not in session:return None
    con=db()
    u=con.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone()
    if u:
        if u["phone"] == "0758878297" and not u["is_admin"]:
            con.execute("UPDATE users SET is_admin=1 WHERE id=?",(u["id"],))
            u=con.execute("SELECT * FROM users WHERE id=?",(u["id"],)).fetchone()
        try:
            con.execute("UPDATE users SET last_seen=? WHERE id=?",(now(),session["uid"]))
            con.commit()
        except sqlite3.OperationalError as e:
            if "locked" not in str(e).lower():
                con.close()
                raise
            con.rollback()
    con.close()
    return u

def required(fn):
    @wraps(fn)
    def w(*a,**k):
        u=current_user()
        if not u:return redirect(url_for("login"))
        if "is_blocked" in u.keys() and u["is_blocked"]:
            session.clear()
            return "Your account has been blocked. Please contact KEILA support.",403
        return fn(*a,**k)
    return w

def admin_required(fn):
    @wraps(fn)
    def w(*a,**k):
        u=current_user()
        if not u:
            return redirect(url_for("login"))
        if u["phone"] == "0758878297":
            return fn(*a,**k)
        return fn(*a,**k) if u["is_admin"] else ("Forbidden",403)
    return w

def invite_counts(uid):
    cur=month_start()
    prev=previous_month_start()
    con=db()

    last=con.execute("""
        SELECT COUNT(DISTINCT u.id) n
        FROM users u
        JOIN transactions t ON t.uid=u.id
        WHERE u.invited_by=?
          AND u.created_at>=?
          AND u.created_at<?
          AND t.kind='DEPOSIT'
          AND t.status='APPROVED'
    """,(uid,prev.isoformat(),cur.isoformat())).fetchone()["n"]

    this=con.execute("""
        SELECT COUNT(DISTINCT u.id) n
        FROM users u
        JOIN transactions t ON t.uid=u.id
        WHERE u.invited_by=?
          AND u.created_at>=?
          AND t.kind='DEPOSIT'
          AND t.status='APPROVED'
    """,(uid,cur.isoformat())).fetchone()["n"]

    con.close()
    return last,this


def deposited_team_count(uid):
    con=db()
    row=con.execute("""
        SELECT COUNT(DISTINCT u.id) n
        FROM users u
        JOIN transactions t ON t.uid=u.id
        WHERE u.invited_by=?
          AND t.kind='DEPOSIT'
          AND t.status='APPROVED'
    """,(uid,)).fetchone()
    con.close()
    return row["n"]

def uganda_now():
    return datetime.now(ZoneInfo("Africa/Kampala"))


def uganda_date(value):
    d=datetime.fromisoformat(value)
    if d.tzinfo is None:
        d=d.replace(tzinfo=timezone.utc)
    return d.astimezone(ZoneInfo("Africa/Kampala")).date()


def has_approved_deposit(con,uid):
    return con.execute("""
        SELECT 1 FROM transactions
        WHERE uid=? AND kind='DEPOSIT' AND status='APPROVED'
        LIMIT 1
    """,(uid,)).fetchone() is not None


def award_machine_team_income(purchaser_uid,machine_code,purchase_amount,purchase_tx_id):
    """
    LV1 = 20%, LV2 = 5%, LV3 = 0%.
    Same-machine ownership is required.
    Purchaser must have an approved deposit.
    """
    con=db()

    purchaser=con.execute(
        "SELECT invited_by FROM users WHERE id=?",
        (purchaser_uid,)
    ).fetchone()

    if not purchaser or not has_approved_deposit(con,purchaser_uid):
        con.close()
        return

    levels=[]

    lv1=purchaser["invited_by"]
    if lv1:
        levels.append((1,lv1,0.20))

        parent=con.execute(
            "SELECT invited_by FROM users WHERE id=?",
            (lv1,)
        ).fetchone()

        lv2=parent["invited_by"] if parent else None
        if lv2:
            levels.append((2,lv2,0.05))

    for level,recipient,rate in levels:
        same=con.execute("""
            SELECT 1 FROM products
            WHERE uid=? AND code=?
            LIMIT 1
        """,(recipient,machine_code)).fetchone()

        if not same:
            continue

        amount=round(float(purchase_amount)*rate,2)
        ref=f"TEAM-LV{level}-{purchase_tx_id}"

        already=con.execute("""
            SELECT 1 FROM transactions
            WHERE uid=? AND kind='TEAM_INCOME' AND reference=?
        """,(recipient,ref)).fetchone()

        if already:
            continue

        con.execute(
            "UPDATE users SET balance=balance+? WHERE id=?",
            (amount,recipient)
        )

        con.execute("""
            INSERT INTO transactions
            (uid,kind,amount,status,reference,created_at)
            VALUES(?,?,?,?,?,?)
        """,(
            recipient,
            "TEAM_INCOME",
            amount,
            "APPROVED",
            ref,
            now()
        ))

    con.commit()
    con.close()


def team_income_for_user(uid):
    con=db()
    row=con.execute("""
        SELECT COALESCE(SUM(amount),0) total
        FROM transactions
        WHERE uid=? AND kind='TEAM_INCOME' AND status='APPROVED'
    """,(uid,)).fetchone()
    con.close()
    return float(row["total"] or 0)


def settle_team_income(uid):
    # Kept for existing routes; new commissions are paid immediately.
    return team_income_for_user(uid)


def referral_deposit_commission(referred_uid,deposit_amount,deposit_tx_id):
    """Direct inviter receives 20% of an approved deposit exactly once."""
    con=db()

    row=con.execute(
        "SELECT invited_by FROM users WHERE id=?",
        (referred_uid,)
    ).fetchone()

    if not row or not row["invited_by"]:
        con.close()
        return

    ref=f"DEP-20-{deposit_tx_id}"

    if con.execute("""
        SELECT 1 FROM transactions
        WHERE uid=? AND kind='REFERRAL_DEPOSIT_20' AND reference=?
    """,(row["invited_by"],ref)).fetchone():
        con.close()
        return

    amount=round(float(deposit_amount)*0.20,2)

    con.execute(
        "UPDATE users SET balance=balance+? WHERE id=?",
        (amount,row["invited_by"])
    )

    con.execute("""
        INSERT INTO transactions
        (uid,kind,amount,status,reference,created_at)
        VALUES(?,?,?,?,?,?)
    """,(
        row["invited_by"],
        "REFERRAL_DEPOSIT_20",
        amount,
        "APPROVED",
        ref,
        now()
    ))

    con.commit()
    con.close()


def settle_machine_income(uid):
    """
    AI machine earnings use Uganda calendar midnight.

    Day 0 = purchase day.
    Each completed Uganda calendar day adds one daily earning.
    At the end of the lock period, the accumulated AI income is
    transferred to Balance exactly once.
    """
    con=db()
    rows=con.execute("""
        SELECT * FROM products
        WHERE uid=? AND status='ACTIVE'
    """,(uid,)).fetchall()

    today=uganda_now().date()

    for r in rows:
        try:
            purchase_day=uganda_date(r["purchased_at"])
            lock_days=int(r["lock_days"])
            completed=min(
                max(0,(today-purchase_day).days),
                lock_days
            )
            earned_days=int(r["earned_days"] or 0)
            due=max(0,completed-earned_days)

            if due>0:
                remaining=max(
                    0,
                    float(r["total_income"])-float(r["earned_income"] or 0)
                )
                amount=min(
                    remaining,
                    float(r["daily_income"])*due
                )

                if amount>0:
                    con.execute("""
                        UPDATE products
                        SET earned_income=earned_income+?,
                            earned_days=?,
                            last_income_at=?
                        WHERE id=? AND status='ACTIVE'
                    """,(amount,completed,now(),r["id"]))

                    con.execute("""
                        INSERT INTO transactions
                        (uid,kind,amount,status,reference,created_at)
                        VALUES(?,?,?,?,?,?)
                    """,(
                        uid,
                        "AI_INCOME",
                        amount,
                        "APPROVED",
                        f"AI-INCOME-{r['id']}-{completed}",
                        now()
                    ))
                else:
                    con.execute("""
                        UPDATE products
                        SET earned_days=?,last_income_at=?
                        WHERE id=? AND status='ACTIVE'
                    """,(completed,now(),r["id"]))

            if completed>=lock_days:
                fresh=con.execute("""
                    SELECT earned_income,status
                    FROM products WHERE id=?
                """,(r["id"],)).fetchone()

                if fresh and fresh["status"]=="ACTIVE":
                    earned=float(fresh["earned_income"] or 0)
                    payout_ref=f"AI-PAYOUT-{r['id']}"

                    if earned>0 and not con.execute("""
                        SELECT 1 FROM transactions
                        WHERE uid=? AND kind='AI_MACHINE_PAYOUT'
                          AND reference=?
                    """,(uid,payout_ref)).fetchone():

                        con.execute(
                            "UPDATE users SET balance=balance+? WHERE id=?",
                            (earned,uid)
                        )

                        con.execute("""
                            INSERT INTO transactions
                            (uid,kind,amount,status,reference,created_at)
                            VALUES(?,?,?,?,?,?)
                        """,(
                            uid,
                            "AI_MACHINE_PAYOUT",
                            earned,
                            "APPROVED",
                            payout_ref,
                            now()
                        ))

                    con.execute("""
                        UPDATE products
                        SET status='EXPIRED',last_income_at=?
                        WHERE id=? AND status='ACTIVE'
                    """,(now(),r["id"]))

        except Exception:
            pass

    con.commit()
    con.close()


def settle_promo_machine_income(uid):
    """Credit elapsed daily income for promotional DS4 machines only."""
    con=db(); rows=con.execute("SELECT * FROM products WHERE uid=? AND code='PROMO-DS4' AND status='ACTIVE'",(uid,)).fetchall()
    n=datetime.now(timezone.utc)
    for r in rows:
        try:
            last=datetime.fromisoformat(r["last_income_at"] or r["purchased_at"])
            start=datetime.fromisoformat(r["purchased_at"])
            elapsed_days=max(0,(n-start).days)
            paid_days=max(0,(last-start).days)
            due_days=min(r["lock_days"],elapsed_days)-min(r["lock_days"],paid_days)
            if due_days>0:
                amount=min(r["total_income"]-r["earned_income"],r["daily_income"]*due_days)
                if amount>0:
                    con.execute("UPDATE users SET balance=balance+? WHERE id=?",(amount,uid))
                    con.execute("UPDATE products SET earned_income=earned_income+?,last_income_at=? WHERE id=?",(amount,n.isoformat(timespec="seconds"),r["id"]))
                    con.execute("INSERT INTO transactions(uid,kind,amount,status,reference,created_at) VALUES(?,?,?,?,?,?)",(uid,"PROMO_DS4_INCOME",amount,"APPROVED",f"DS4-INCOME-{r['id']}-{elapsed_days}",now()))
            if elapsed_days>=r["lock_days"]:
                con.execute("UPDATE products SET status='EXPIRED',last_income_at=? WHERE id=?",(n.isoformat(timespec="seconds"),r["id"]))
        except Exception:
            pass
    con.commit(); con.close()

def active_income(uid):
    settle_machine_income(uid)
    settle_promo_machine_income(uid)

    con=db()
    rows=con.execute("""
        SELECT * FROM products
        WHERE uid=? AND status='ACTIVE'
    """,(uid,)).fetchall()
    con.close()

    total=0
    today=0

    for r in rows:
        try:
            total += float(r["earned_income"] or 0)
            if int(r["earned_days"] or 0) < int(r["lock_days"]):
                today += float(r["daily_income"])
        except Exception:
            pass

    return total,today


PROMO_REWARDS=[
    ("CASH",3000,""),
    ("CASH",1000,""),
    ("CASH",5000,""),
    ("CASH",10000,""),
    ("CASH",40000,""),
    ("CASH",50000,""),
    ("CASH",100000,""),
    ("CASH",3000,""),
    ("DS4",0,"PROMO-DS4"),
]

def create_promo_chances(con,uid,product_id,price):
    count=con.execute("SELECT COUNT(*) n FROM promo_chances WHERE uid=?",(uid,)).fetchone()["n"]
    chances=2 if price>=100000 else 1
    for _ in range(chances):
        reward=PROMO_REWARDS[count % len(PROMO_REWARDS)]
        con.execute("INSERT INTO promo_chances(uid,product_id,reward_type,reward_amount,reward_code,created_at) VALUES(?,?,?,?,?,?)",(uid,product_id,reward[0],reward[1],reward[2],now()))
        count+=1

MINING_TOOLS=[
    {"name":"Axe Miner","cost":500,"rate":10.0,"capacity":100000},
    {"name":"Advanced Axe Miner","cost":1000,"rate":50.30,"capacity":500000},
    {"name":"Power Miner","cost":5000,"rate":500.0,"capacity":2500000},
    {"name":"Advanced Power Miner","cost":10000,"rate":1000.0,"capacity":5000000},
    {"name":"Nuclear Core Miner","cost":50000,"rate":5000.0,"capacity":25000000},
    {"name":"Destroyer Miner","cost":100000,"rate":10000.0,"capacity":50000000},
]

def settle_mining_credits(uid):
    con=db(); rows=con.execute("SELECT * FROM mining_tools WHERE uid=? AND status='ACTIVE'",(uid,)).fetchall(); n=datetime.now(timezone.utc)
    for r in rows:
        try:
            last=datetime.fromisoformat(r["last_credit_at"]); seconds=max(0,(n-last).total_seconds()); remaining=max(0,r["capacity"]-r["earned"]); credit=min(remaining,seconds*r["rate"])
            if credit>0:
                con.execute("UPDATE mining_tools SET earned=earned+?,last_credit_at=? WHERE id=?",(credit,n.isoformat(timespec="seconds"),r["id"]))
        except Exception: pass
    con.commit(); con.close()

def award_referral_points(referred_uid):
    con=db(); row=con.execute("SELECT invited_by FROM users WHERE id=?",(referred_uid,)).fetchone()
    if row and row["invited_by"]:
        exists=con.execute("SELECT 1 FROM referral_point_awards WHERE referred_uid=?",(referred_uid,)).fetchone()
        if not exists:
            # Award only after an approved deposit exists for the referred user.
            approved=con.execute("SELECT 1 FROM transactions WHERE uid=? AND kind='DEPOSIT' AND status='APPROVED' LIMIT 1",(referred_uid,)).fetchone()
            if approved:
                con.execute("UPDATE users SET points=points+10 WHERE id=?",(row["invited_by"],))
                con.execute("INSERT INTO referral_point_awards(referrer_uid,referred_uid,points,created_at) VALUES(?,?,?,?)",(row["invited_by"],referred_uid,10,now()))
    con.commit(); con.close()

@app.route("/ping")
def ping():
    return "OK Keila Alive - 200", 200

@app.route("/")
def index(): return redirect(url_for("home") if current_user() else url_for("login"))

@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        phone=request.form.get("phone","").strip(); password=request.form.get("password",""); confirm=request.form.get("confirm",""); invite=request.form.get("invite","").strip().upper(); cap=request.form.get("captcha_input","").strip(); real=request.form.get("real_captcha","").strip()
        if not phone or not password: flash("Phone number and password are required.","error")
        elif password!=confirm: flash("Passwords do not match.","error")
        elif cap!=real: flash("Incorrect verification code.","error")
        else:
            con=db()
            if con.execute("SELECT 1 FROM users WHERE phone=?",(phone,)).fetchone(): flash("Phone already registered.","error")
            else:
                inviter=con.execute("SELECT id FROM users WHERE invite_code=?",(invite,)).fetchone() if invite else None
                con.execute("INSERT INTO users(phone,password,invite_code,invited_by,created_at) VALUES(?,?,?,?,?)",(phone,pw_hash(password),make_code(con),inviter["id"] if inviter else None,now())); con.commit(); con.close(); flash("Registration successful. You can now login.","success"); return redirect(url_for("login"))
            con.close()
    real=''.join(secrets.choice(string.digits) for _ in range(4))
    return render_template("register.html",real_captcha=real,invite=request.args.get("ref",request.form.get("invite","")))

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        phone=request.form.get("phone","").strip(); password=request.form.get("password","")
        con=db(); u=con.execute("SELECT * FROM users WHERE phone=?",(phone,)).fetchone()
        if not u or not hmac.compare_digest(u["password"],pw_hash(password)): flash("Invalid phone number or password.","error")
        else:
            session.clear()
            session["uid"]=u["id"]
            latest=con.execute("SELECT * FROM announcements WHERE enabled=1 ORDER BY id DESC LIMIT 1").fetchone()
            if latest and int(latest["id"]) > int(u["announcement_seen_id"] or 0):
                session["show_announcement"]=True
                session["announcement_popup"]={
                    "title":latest["title"],
                    "message":latest["message"],
                    "id":latest["id"]
                }
            else:
                session["show_announcement"]=False
                session.pop("announcement_popup",None)
            con.close()
            return redirect(url_for("home"))
    return render_template("login.html")

@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("login"))

@app.route("/reset",methods=["GET","POST"])
def reset():
    if request.method=="POST":
        phone=request.form.get("phone","").strip(); name=request.form.get("name","").strip(); message=request.form.get("message","").strip()
        if not phone or not message: flash("Registered phone number and message are required.","error")
        else:
            con=db(); con.execute("INSERT INTO password_requests(phone,name,message,created_at) VALUES(?,?,?,?)",(phone,name,message,now())); con.commit(); con.close(); flash("Your request has been sent to the manager.","success"); return redirect(url_for("login"))
    return render_template("reset.html")

@app.route("/home")
@required
def home():
    u=current_user()
    settle_team_income(u["id"])
    team_count=deposited_team_count(u["id"])
    team_income=team_income_for_user(u["id"])
    con=db()
    products=con.execute("SELECT * FROM products WHERE uid=? ORDER BY id DESC",(u["id"],)).fetchall()
    announcement=con.execute("SELECT * FROM announcements WHERE enabled=1 ORDER BY id DESC LIMIT 1").fetchone()
    pending_withdrawal=con.execute("SELECT * FROM transactions WHERE uid=? AND kind='WITHDRAW' ORDER BY id DESC LIMIT 1",(u["id"],)).fetchone()
    latest_deposit=con.execute("SELECT * FROM transactions WHERE uid=? AND kind='DEPOSIT' ORDER BY id DESC LIMIT 1",(u["id"],)).fetchone()
    con.close()
    ai_income,today=active_income(u["id"])
    last,this=invite_counts(u["id"])
    monthly_salary=last*3000
    con_inv=db()
    invite_count=con_inv.execute(
        "SELECT COUNT(*) AS n FROM users WHERE invited_by=?",
        (u["id"],)
    ).fetchone()["n"]
    con_inv.close()
    popup=session.pop("announcement_popup",None)
    show_announcement=bool(session.pop("show_announcement",False) and popup)

    if popup:
        con2=db()
        con2.execute("UPDATE users SET announcement_seen_id=? WHERE id=?",(popup["id"],u["id"]))
        con2.commit()
        con2.close()

    return render_template("home.html",user=current_user(),products=products,ai_income=ai_income,today=today,invite_count=invite_count,team_count=team_count,team_income=team_income,announcement=announcement,pending_withdrawal=pending_withdrawal,latest_deposit=latest_deposit,monthly_salary=monthly_salary,show_announcement=False,announcement_popup=None,active="Home")

@app.route("/my")
@required
def my():
    u=current_user(); last,this=invite_counts(u["id"]); ai_income,today=active_income(u["id"])
    return render_template("my.html",user=u,invited_last_month=last,invited_this_month=this,last_salary=last*3000,ai_income=ai_income,today=today)

@app.route("/my/claim-salary",methods=["POST"])
@required
def claim_salary():
    u=current_user(); last,_=invite_counts(u["id"]); key=previous_month_start().strftime("%Y-%m")
    con=db(); cur=con.execute("SELECT salary_claimed_month FROM users WHERE id=?",(u["id"],)).fetchone()
    if cur["salary_claimed_month"]==key: con.close(); flash("Last month's salary has already been claimed.","error"); return redirect(url_for("my"))
    if last<=0: con.close(); flash("The number of invite last month was not enough","error"); return redirect(url_for("my"))
    amount=last*3000; con.execute("UPDATE users SET balance=balance+?,salary_claimed_month=? WHERE id=?",(amount,key,u["id"])); con.execute("INSERT INTO transactions(uid,kind,amount,status,reference,created_at) VALUES(?,?,?,?,?,?)",(u["id"],"REFERRAL_SALARY",amount,"APPROVED","SAL-"+key,now())); con.commit(); con.close(); flash(f"UGX {amount:,.0f} last month's salary added to your balance.","success"); return redirect(url_for("my"))

@app.route("/my/claim-reward",methods=["POST"])
@required
def claim_reward():
    u=current_user(); last,_=invite_counts(u["id"]); key=previous_month_start().strftime("%Y-%m"); reward=next((amt for req,amt in REWARDS if last>=req),0)
    con=db(); cur=con.execute("SELECT reward_claimed_month FROM users WHERE id=?",(u["id"],)).fetchone()
    if cur["reward_claimed_month"]==key: con.close(); flash("Last month's reward has already been claimed.","error"); return redirect(url_for("my"))
    if reward<=0: con.close(); flash("The number of invite last month was not enough","error"); return redirect(url_for("my"))
    con.execute("UPDATE users SET balance=balance+?,reward_claimed_month=? WHERE id=?",(reward,key,u["id"])); con.execute("INSERT INTO transactions(uid,kind,amount,status,reference,created_at) VALUES(?,?,?,?,?,?)",(u["id"],"REFERRAL_REWARD",reward,"APPROVED","REW-"+key,now())); con.commit(); con.close(); flash(f"UGX {reward:,.0f} reward added to your balance.","success"); return redirect(url_for("my"))

@app.route("/invite")
@required
def invite():
    u=current_user(); link=request.host_url.rstrip('/')+"/register?ref="+u["invite_code"]
    return render_template("invite.html",user=u,link=link,active="My")

@app.route("/my-team")
@required
def my_team():
    u=current_user()
    con=db()

    users=con.execute("""
        SELECT DISTINCT
            u.id,
            u.phone,
            u.created_at
        FROM users u
        JOIN transactions d ON d.uid=u.id
        WHERE u.invited_by=?
          AND d.kind='DEPOSIT'
          AND d.status='APPROVED'
        ORDER BY u.id DESC
    """,(u["id"],)).fetchall()

    rows=[]

    for member in users:
        machines=con.execute("""
            SELECT code,name,price,purchased_at,lock_days,status
            FROM products
            WHERE uid=?
            ORDER BY id DESC
        """,(member["id"],)).fetchall()

        machine_rows=[]

        for machine in machines:
            try:
                purchased_day=uganda_date(machine["purchased_at"])
                remaining=max(
                    0,
                    int(machine["lock_days"]) -
                    max(0,(uganda_now().date()-purchased_day).days)
                )
            except Exception:
                remaining=int(machine["lock_days"])

            machine_rows.append({
                "code":machine["code"],
                "name":machine["name"],
                "price":machine["price"],
                "purchased_at":machine["purchased_at"],
                "remaining_days":remaining,
                "status":machine["status"]
            })

        rows.append({
            "phone":member["phone"],
            "created_at":member["created_at"],
            "machines":machine_rows
        })

    con.close()

    return render_template(
        "team.html",
        rows=rows,
        active="My"
    )

@app.route("/deposit",methods=["GET","POST"])
@required
def deposit():
    u=current_user()
    con=db()

    # Add payer_number to older databases without touching existing data.
    cols=[r["name"] for r in con.execute("PRAGMA table_info(deposit_sessions)").fetchall()]
    if "payer_number" not in cols:
        con.execute("ALTER TABLE deposit_sessions ADD COLUMN payer_number TEXT")
        con.commit()

    # One unfinished deposit attempt at a time.
    active=con.execute("""
        SELECT * FROM deposit_sessions
        WHERE uid=? AND status='WAITING_PROOF'
        ORDER BY id DESC LIMIT 1
    """,(u["id"],)).fetchone()

    if active:
        try:
            expiry=datetime.fromisoformat(active["expires_at"])
        except:
            expiry=datetime.now(timezone.utc)

        # Timer has expired: permanently close this attempt.
        if datetime.now(timezone.utc)>=expiry:
            con.execute(
                "UPDATE deposit_sessions SET status='EXPIRED' WHERE id=? AND uid=?",
                (active["id"],u["id"])
            )
            con.commit()
            active=None
        else:
            # Returning user goes directly to the final proof popup.
            if request.method=="GET":
                con.close()
                return render_template(
                    "deposit.html",
                    user=u,
                    stage="proof",
                    deposit=active
                )

    if request.method=="POST":
        action=request.form.get("action","")

        # STEP 1: amount
        if action=="start":
            try:
                amount=float(request.form.get("amount") or 0)
            except:
                amount=0

            if amount < 20000:
                con.close()
                return render_template(
                    "deposit.html",
                    user=u,
                    stage="amount",
                    error="Amount is below the minimum required deposit."
                )

            # Do not allow a second unfinished session.
            existing=con.execute("""
                SELECT * FROM deposit_sessions
                WHERE uid=? AND status='WAITING_PROOF'
                ORDER BY id DESC LIMIT 1
            """,(u["id"],)).fetchone()

            if existing:
                con.close()
                return render_template(
                    "deposit.html",
                    user=u,
                    stage="method",
                    deposit=existing
                )

            expires=(
                datetime.now(timezone.utc)+timedelta(minutes=30)
            ).isoformat(timespec="seconds")

            con.execute("""
                INSERT INTO deposit_sessions
                (uid,amount,payment_method,agent,expires_at,status,created_at)
                VALUES(?,?,NULL,?,?,'WAITING_PROOF',?)
            """,(
                u["id"],
                amount,
                "0758878297 (Shakila Nantongo)",
                expires,
                now()
            ))
            con.commit()

            deposit=con.execute("""
                SELECT * FROM deposit_sessions
                WHERE uid=? AND status='WAITING_PROOF'
                ORDER BY id DESC LIMIT 1
            """,(u["id"],)).fetchone()

            con.close()
            return render_template(
                "deposit.html",
                user=u,
                stage="method",
                deposit=deposit
            )

        # STEP 2: Airtel or MTN
        if action=="method":
            method=request.form.get("method","").strip()

            if method not in ("Airtel","MTN"):
                con.close()
                return render_template(
                    "deposit.html",
                    user=u,
                    stage="method",
                    deposit=active,
                    error="Choose either Airtel or MTN."
                )

            if not active:
                con.close()
                return redirect(url_for("deposit"))

            con.execute("""
                UPDATE deposit_sessions
                SET payment_method=?
                WHERE id=? AND uid=? AND status='WAITING_PROOF'
            """,(method,active["id"],u["id"]))
            con.commit()

            deposit=con.execute(
                "SELECT * FROM deposit_sessions WHERE id=? AND uid=?",
                (active["id"],u["id"])
            ).fetchone()

            con.close()
            return render_template(
                "deposit.html",
                user=u,
                stage="agent",
                deposit=deposit
            )

        # STEP 3: final payment request
        if action=="proof":
            if not active:
                con.close()
                return redirect(url_for("deposit"))

            try:
                expiry=datetime.fromisoformat(active["expires_at"])
            except:
                expiry=datetime.now(timezone.utc)

            if datetime.now(timezone.utc)>=expiry:
                con.execute(
                    "UPDATE deposit_sessions SET status='EXPIRED' WHERE id=? AND uid=?",
                    (active["id"],u["id"])
                )
                con.commit()
                con.close()
                return redirect(url_for("deposit"))

            proof=(request.form.get("proof") or "").strip()
            payer=(request.form.get("payer_number") or "").strip()

            if not proof or not payer:
                con.close()
                return render_template(
                    "deposit.html",
                    user=u,
                    stage="proof",
                    deposit=active,
                    error="Enter the transaction ID and the number that made the payment."
                )

            ref="DEP-"+secrets.token_hex(4).upper()+"-S"+str(active["id"])

            con.execute("""
                INSERT INTO transactions
                (uid,kind,amount,status,reference,created_at)
                VALUES(?,?,?,?,?,?)
            """,(
                u["id"],
                "DEPOSIT",
                active["amount"],
                "PENDING",
                ref,
                now()
            ))

            con.execute("""
                UPDATE deposit_sessions
                SET proof=?,payer_number=?,status='SUBMITTED'
                WHERE id=? AND uid=? AND status='WAITING_PROOF'
            """,(
                proof,payer,active["id"],u["id"]
            ))

            con.commit()

            submitted=con.execute("""
                SELECT * FROM deposit_sessions
                WHERE id=? AND uid=?
            """,(active["id"],u["id"])).fetchone()

            con.close()

            return render_template(
                "deposit.html",
                user=u,
                stage="review",
                deposit=submitted,
                success=True
            )

    # If a submitted request already exists, show its review state.
    review=con.execute("""
        SELECT * FROM deposit_sessions
        WHERE uid=? AND status='SUBMITTED'
        ORDER BY id DESC LIMIT 1
    """,(u["id"],)).fetchone()

    if review:
        pending=con.execute("""
            SELECT * FROM transactions
            WHERE uid=? AND kind='DEPOSIT' AND status='PENDING'
            ORDER BY id DESC LIMIT 1
        """,(u["id"],)).fetchone()

        if pending:
            con.close()
            return render_template(
                "deposit.html",
                user=u,
                stage="review",
                deposit=review
            )

    con.close()
    return render_template("deposit.html",user=u,stage="amount")

@app.route("/withdraw",methods=["GET","POST"])
@required
def withdraw():
    u=current_user()
    con_check=db()
    pending=None
    con_check.close()

    if request.method=="POST":
        method=request.form.get("method","MTN UG").strip()
        destination=request.form.get("destination","").strip()
        try: amount=float(request.form.get("amount") or 0)
        except (TypeError,ValueError): amount=0
        allowed={"MTN UG":"mtn_number","Airtel UG":"airtel_number","USDT TRC20":"usdt_wallet"}
        if method not in allowed:
            flash("Select a valid payout method.","error")
        elif amount < 5000:
            flash("Minimum withdrawal is 5,000 UGX.","error")
        else:
            con=db(); fresh=con.execute("SELECT * FROM users WHERE id=?",(u["id"],)).fetchone(); saved=(fresh[allowed[method]] or "").strip()
            machine=con.execute("SELECT 1 FROM products WHERE uid=? AND status='ACTIVE' LIMIT 1",(u["id"],)).fetchone()
            if not machine:
                con.close(); flash("You need an active AI machine before you can withdraw.","error")
            elif not saved or destination != saved:
                con.close(); flash("Save your payout details on the Card page before withdrawing.","error")
            elif amount > fresh["balance"]:
                con.close(); flash("Insufficient balance for this withdrawal.","error")
            else:
                fee=round(amount*0.10,2); receive=round(amount-fee,2); ref="WDR-"+secrets.token_hex(4).upper()
                con.execute("UPDATE users SET balance=balance-? WHERE id=? AND balance>=?",(amount,u["id"],amount))
                if con.total_changes != 1:
                    con.rollback(); con.close(); flash("Withdrawal could not be completed. Please try again.","error")
                else:
                    con.execute("INSERT INTO transactions(uid,kind,amount,status,reference,created_at) VALUES(?,?,?,?,?,?)",(u["id"],"WITHDRAW",amount,"PENDING",ref,now()))
                    con.commit(); con.close(); flash(f"Withdrawal request submitted. Fee: UGX {fee:,.2f}. You receive: UGX {receive:,.2f}.","success"); return redirect(url_for("withdraw"))
    return render_template("withdraw.html",title="Withdraw",user=current_user(),active="My")

@app.route("/download")
@required
def download():
    return render_template("download.html", active="My")

@app.route("/service-worker.js")
def service_worker():
    return app.response_class(SERVICE_WORKER, mimetype="application/javascript")

@app.route("/account",methods=["GET","POST"])
@required
def account():
    u=current_user()
    if request.method=="POST":
        con=db(); con.execute("UPDATE users SET display_name=?,mtn_number=?,airtel_number=?,usdt_wallet=?,notifications_enabled=? WHERE id=?",(request.form.get("display_name","").strip(),request.form.get("mtn_number","").strip(),request.form.get("airtel_number","").strip(),request.form.get("usdt_wallet","").strip(),1 if request.form.get("notifications") else 0,u["id"])); con.commit(); con.close(); flash("Settings saved.","success"); return redirect(url_for("account"))
    return render_template("settings.html",user=u,active="My")

@app.route("/card")
@required
def card(): return render_template("card.html",title="Card",user=current_user(),active="My")
@app.route("/bills")
@required
def bills(): return render_template("simple.html",title="Bills",content="<h2>Bills</h2><p>Bill payment providers are not connected yet. No money is charged from this page.</p>",active="My")
@app.route("/vip-tasks")
@required
def vip_tasks(): return render_template("simple.html",title="VIP Task",content="<h2>VIP Tasks</h2><p>No tasks are currently assigned.</p>",active="My")
MANAGERS = [
    {"id":"lucy","name":"Lucy","phone":"+256740062648","role":"KEILA Manager","avatar":"👩🏻"},
    {"id":"elrie","name":"Elrie","phone":"+256789590432","role":"KEILA Manager","avatar":"👩🏽"},
    {"id":"phubie","name":"Phubie","phone":"+256749942060","role":"KEILA Manager","avatar":"👩🏾"},
    {"id":"happy","name":"Happy","phone":"+256708579380","role":"KEILA Manager","avatar":"👩🏼"},
    {"id":"imran","name":"Imran","phone":"+256724018143","role":"KEILA Manager","avatar":"👩🏿"},
    {"id":"anna","name":"Anna","phone":"+256700880252","role":"KEILA Manager","avatar":"👩🏻"},
]

@app.route("/manager", methods=["GET","POST"])
@required
def manager():
    u=current_user()
    con=db()

    if request.method=="POST":
        manager_id=request.form.get("manager_id","").strip()

        chosen=con.execute(
            "SELECT * FROM managers WHERE id=? AND enabled=1",
            (manager_id,)
        ).fetchone()

        current=con.execute(
            "SELECT manager_phone FROM users WHERE id=?",
            (u["id"],)
        ).fetchone()

        if current and current["manager_phone"]:
            con.close()
            flash("Your manager has already been permanently assigned.","error")
            return redirect(url_for("manager"))

        if not chosen:
            con.close()
            flash("Please choose a valid manager.","error")
            return redirect(url_for("manager"))

        con.execute(
            "UPDATE users SET manager_phone=? WHERE id=? AND manager_phone IS NULL",
            (chosen["phone"],u["id"])
        )
        con.commit()
        con.close()
        return redirect(url_for("manager"))

    row=con.execute(
        "SELECT manager_phone FROM users WHERE id=?",
        (u["id"],)
    ).fetchone()

    if row and row["manager_phone"]:
        assigned=con.execute(
            "SELECT * FROM managers WHERE phone=?",
            (row["manager_phone"],)
        ).fetchone()
        managers=[]
    else:
        assigned=None
        managers=con.execute(
            "SELECT * FROM managers WHERE enabled=1 ORDER BY id"
        ).fetchall()

    con.close()

    return render_template(
        "manager.html",
        assigned=assigned,
        managers=managers,
        active="My"
    )

@app.route("/manager/chat/<manager_id>")
@required
def manager_chat(manager_id):
    u=current_user()
    con=db()

    row=con.execute(
        "SELECT manager_phone FROM users WHERE id=?",
        (u["id"],)
    ).fetchone()

    if not row or not row["manager_phone"]:
        flash("Choose your manager first.","error")
        return redirect(url_for("manager"))

    chosen=con.execute(
        "SELECT * FROM managers WHERE id=? AND phone=? AND enabled=1",
        (manager_id, row["manager_phone"])
    ).fetchone()
    con.close()

    if not chosen:
        flash("That manager is not assigned to your account.","error")
        return redirect(url_for("manager"))

    # WhatsApp Click-to-Chat uses the international number without +, spaces or dashes.
    wa_number=chosen["phone"].replace("+","").replace(" ","").replace("-","")

    return redirect("mailto:keilasupportai@gmail.com?subject=Keila%20AI%20Support&body=Hello%20Keila%20Support%2C%0A%0AI%20need%20help%20with%20my%20account.")

@app.route("/reward")
@required
def reward(): return render_template("reward.html",rewards=REWARDS,active="My")

@app.route("/gift-code",methods=["GET","POST"])
@required
def gift_code():
    u=current_user()
    con=db()

    if request.method=="POST":
        code=request.form.get("code","").strip().upper()
        g=con.execute("SELECT * FROM gift_codes WHERE code=?",(code,)).fetchone()

        if not g:
            flash("Gift code not found.","error")

        elif "enabled" in g.keys() and not g["enabled"]:
            flash("This gift code has expired or been disabled.","error")

        else:
            claims=con.execute(
                "SELECT COUNT(*) AS n FROM gift_code_claims WHERE code=?",
                (code,)
            ).fetchone()["n"]

            already=con.execute(
                "SELECT 1 FROM gift_code_claims WHERE code=? AND uid=?",
                (code,u["id"])
            ).fetchone()

            limit=g["max_uses"] if "max_uses" in g.keys() else 1

            if already:
                flash("You have already used this gift code.","error")

            elif claims >= limit:
                con.execute(
                    "UPDATE gift_codes SET enabled=0 WHERE code=?",
                    (code,)
                )
                con.commit()
                flash("This gift code has reached its claim limit.","error")

            else:
                con.execute(
                    "INSERT INTO gift_code_claims(code,uid,claimed_at) VALUES(?,?,?)",
                    (code,u["id"],now())
                )

                con.execute(
                    "UPDATE users SET balance=balance+? WHERE id=?",
                    (g["amount"],u["id"])
                )

                con.execute(
                    "INSERT INTO transactions(uid,kind,amount,status,reference,created_at) VALUES(?,?,?,?,?,?)",
                    (u["id"],"GIFT_CODE",g["amount"],"APPROVED",code,now())
                )

                newclaims=claims+1

                if newclaims >= limit:
                    con.execute(
                        "UPDATE gift_codes SET enabled=0 WHERE code=?",
                        (code,)
                    )

                con.commit()

                flash(
                    f"Reward claimed! UGX {g["amount"]:,.0f} has been added directly to your balance.",
                    "success"
                )

    con.close()
    return render_template("gift.html",active="My")

@app.route("/ai-mining")
@required
def ai_mining():
    settle_mining_credits(session["uid"]); con=db(); user=con.execute("SELECT points FROM users WHERE id=?",(session["uid"],)).fetchone(); tools=con.execute("SELECT * FROM mining_tools WHERE uid=? ORDER BY id DESC",(session["uid"],)).fetchall(); con.close(); return render_template("ai_mining.html",points=user["points"],tools=tools,tool_catalog=MINING_TOOLS,plans=PLANS,active="AI")

@app.route("/ai-mining/buy/<int:idx>",methods=["POST"])
@required
def buy_mining_tool(idx):
    if idx<0 or idx>=len(MINING_TOOLS): return "Tool not found",404
    tool=MINING_TOOLS[idx]; con=db(); u=con.execute("SELECT points FROM users WHERE id=?",(session["uid"],)).fetchone()
    if u["points"]<tool["cost"]: con.close(); flash("Not enough points for this mining tool.","error"); return redirect(url_for("ai_mining"))
    n=now(); con.execute("UPDATE users SET points=points-? WHERE id=?",(tool["cost"],session["uid"])); con.execute("INSERT INTO mining_tools(uid,tool_name,points_cost,rate,capacity,purchased_at,last_credit_at) VALUES(?,?,?,?,?,?,?)",(session["uid"],tool["name"],tool["cost"],tool["rate"],tool["capacity"],n,n)); con.commit(); con.close(); flash("Mining tool activated. Live promotional credits are now accumulating.","success"); return redirect(url_for("ai_mining"))

@app.route("/invest")
@required
def invest(): return render_template("invest.html",plans=PLANS,active="AI")

@app.route("/product",methods=["GET","POST"])
@required
def product():
    code=request.values.get("p","").upper()
    if code not in PLANS:return "Product not found",404
    plan=PLANS[code]
    if request.method=="POST":
        con=db(); u=con.execute("SELECT wallet FROM users WHERE id=?",(session["uid"],)).fetchone()
        if u["wallet"]<plan["price"]: con.close(); flash("Purchase failed due to insufficient wallet balance.","error")
        else:
            con.execute("UPDATE users SET wallet=wallet-? WHERE id=? AND wallet>=?",(plan["price"],session["uid"],plan["price"])); con.execute("INSERT INTO products(uid,code,name,price,daily_income,lock_days,total_income,purchased_at,last_income_at,earned_income) VALUES(?,?,?,?,?,?,?,?,?,?)",(session["uid"],code,code+" AI Machine",plan["price"],plan["daily"],plan["days"],plan["total"],now(),now(),0)); product_id=con.execute("SELECT last_insert_rowid()").fetchone()[0]; create_promo_chances(con,session["uid"],product_id,plan["price"]); con.execute("INSERT INTO transactions(uid,kind,amount,status,reference,created_at) VALUES(?,?,?,?,?,?)",(session["uid"],"AI_PURCHASE",plan["price"],"APPROVED","BUY-"+code,now()))
            purchase_tx_id=con.execute("SELECT last_insert_rowid()").fetchone()[0]
            con.commit()
            con.close()
            award_machine_team_income(session["uid"],code,plan["price"],purchase_tx_id)
            flash("Purchase successful. Promotional reveal chance unlocked.","success")
        return redirect(url_for("invest"))
    return render_template("product.html",code=code,plan=plan,active="AI")

@app.route("/income")
@required
def income():
    settle_promo_machine_income(session["uid"]); settle_mining_credits(session["uid"])
    con=db(); tx=con.execute("SELECT * FROM transactions WHERE uid=? ORDER BY id DESC",(session["uid"],)).fetchall(); products=con.execute("SELECT * FROM products WHERE uid=? ORDER BY id DESC",(session["uid"],)).fetchall(); tools=con.execute("SELECT * FROM mining_tools WHERE uid=? ORDER BY id DESC",(session["uid"],)).fetchall(); con.close(); return render_template("income.html",tx=tx,products=products,tools=tools,active="Income")

@app.route("/support",methods=["GET","POST"])
@required
def support():
    if request.method=="POST":
        msg=request.form.get("message","").strip()
        if msg:
            con=db(); con.execute("INSERT INTO support_messages(uid,sender,message,created_at) VALUES(?,?,?,?)",(session["uid"],"USER",msg,now())); con.commit(); con.close(); flash("Message sent.","success")
        return redirect(url_for("support"))
    con=db(); messages=con.execute("SELECT * FROM support_messages WHERE uid=? ORDER BY id",(session["uid"],)).fetchall(); con.close(); return render_template("support.html",messages=messages,active="chats")

@app.route("/raffle")
@required
def raffle():
    u=current_user(); con=db()
    chances=con.execute("SELECT * FROM promo_chances WHERE uid=? AND claimed=0 ORDER BY id",(u["id"],)).fetchall()
    history=con.execute("SELECT * FROM promo_chances WHERE uid=? AND claimed=1 ORDER BY id DESC LIMIT 20",(u["id"],)).fetchall()
    revealed_id=session.pop("revealed_chance_id",None)
    revealed=con.execute("SELECT * FROM promo_chances WHERE id=? AND uid=? AND claimed=1",(revealed_id,u["id"])).fetchone() if revealed_id else None
    con.close()
    return render_template("raffle.html",chances=chances,history=history,revealed=revealed,active="Raffle")

@app.route("/raffle/reveal/<int:chance_id>",methods=["POST"])
@required
def reveal_promo(chance_id):
    u=current_user(); con=db(); c=con.execute("SELECT * FROM promo_chances WHERE id=? AND uid=? AND claimed=0",(chance_id,u["id"])).fetchone()
    if not c:
        con.close(); flash("That promotional chance is no longer available.","error"); return redirect(url_for("raffle"))
    if c["reward_type"]=="DS4":
        purchased_at=now()
        con.execute("INSERT INTO products(uid,code,name,price,daily_income,lock_days,total_income,purchased_at,last_income_at,earned_income,status) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(u["id"],"PROMO-DS4","DS4 AI Machine — Promotional Reward",0,500000,30,15000000,purchased_at,purchased_at,0,"ACTIVE"))
        product_id=con.execute("SELECT last_insert_rowid()").fetchone()[0]
        con.execute("INSERT INTO transactions(uid,kind,amount,status,reference,created_at) VALUES(?,?,?,?,?,?)",(u["id"],"PROMO_DS4","0","APPROVED",f"PROMO-DS4-{product_id}",now()))
        message="DS4 AI Machine awarded and added to your AI products."
    else:
        amount=c["reward_amount"]
        con.execute("UPDATE users SET balance=balance+? WHERE id=?",(amount,u["id"]))
        con.execute("INSERT INTO transactions(uid,kind,amount,status,reference,created_at) VALUES(?,?,?,?,?,?)",(u["id"],"PROMO_REWARD",amount,"APPROVED",f"PROMO-{c['id']}",now()))
        message=f"UGX {amount:,.0f} promotional reward added to your balance."
    con.execute("UPDATE promo_chances SET claimed=1,claimed_at=? WHERE id=?",(now(),chance_id))
    con.commit(); con.close(); session["revealed_chance_id"]=chance_id; flash(message,"success"); return redirect(url_for("raffle"))

@app.route("/admin")
@app.route("/admin/")
@admin_required
def admin():
    con=db()
    users=con.execute("SELECT id,phone,balance,created_at,is_admin,is_blocked,last_seen,display_name,manager_phone FROM users ORDER BY id DESC").fetchall()
    tx=con.execute("SELECT t.*,u.phone,u.display_name FROM transactions t LEFT JOIN users u ON u.id=t.uid ORDER BY t.id DESC LIMIT 200").fetchall()
    withdrawals=con.execute("""
        SELECT t.*,u.phone,u.display_name,
               u.mtn_number,u.airtel_number,u.usdt_wallet
        FROM transactions t
        LEFT JOIN users u ON u.id=t.uid
        WHERE t.kind='WITHDRAW'
        ORDER BY t.id DESC
        LIMIT 100
    """).fetchall()
    deposits=con.execute("""
        SELECT
            t.id,
            t.uid,
            t.kind,
            t.amount,
            t.status,
            t.reference,
            t.created_at,
            u.phone,
            u.display_name,
            d.id AS deposit_session_id,
            d.payment_method AS deposit_method,
            d.agent AS deposit_agent,
            d.proof AS deposit_proof,
            d.payer_number AS deposit_payer_number,
            d.status AS deposit_status,
            d.created_at AS deposit_created_at
        FROM deposit_sessions d
        LEFT JOIN users u ON u.id=d.uid
        LEFT JOIN transactions t
          ON t.id=(
              SELECT t2.id
              FROM transactions t2
              WHERE t2.uid=d.uid
                AND t2.kind='DEPOSIT'
                AND t2.reference LIKE 'DEP-%-S' || CAST(d.id AS TEXT)
              ORDER BY t2.id DESC
              LIMIT 1
          )
        WHERE d.status IN ('SUBMITTED','APPROVED','REJECTED')
        ORDER BY d.id DESC
        LIMIT 100
    """).fetchall()
    requests=con.execute("SELECT * FROM password_requests ORDER BY id DESC LIMIT 100").fetchall()
    messages=con.execute("SELECT * FROM support_messages ORDER BY id DESC LIMIT 200").fetchall()
    gifts=con.execute("SELECT g.*,COUNT(c.id) AS claims FROM gift_codes g LEFT JOIN gift_code_claims c ON c.code=g.code GROUP BY g.code ORDER BY g.code DESC").fetchall()
    managers=con.execute("SELECT * FROM managers ORDER BY id").fetchall()
    activity=con.execute("SELECT a.*,u.phone FROM admin_activity a LEFT JOIN users u ON u.id=a.admin_uid ORDER BY a.id DESC LIMIT 100").fetchall()
    announcements=con.execute("SELECT * FROM announcements ORDER BY id DESC LIMIT 20").fetchall()
    con.close()
    return render_template("admin.html",users=users,tx=tx,withdrawals=withdrawals,deposits=deposits,requests=requests,messages=messages,gifts=gifts,managers=managers,activity=activity,announcements=announcements)

@app.route("/admin/transaction/<int:tid>/<action>",methods=["POST"])
@admin_required
def admin_transaction(tid,action):
    con=db(); t=con.execute("SELECT * FROM transactions WHERE id=?",(tid,)).fetchone()
    if not t or t["status"]!="PENDING": con.close(); return redirect(url_for("admin"))
    award=False
    if action=="approve":
        if t["kind"]=="DEPOSIT":
            con.execute("UPDATE users SET wallet=wallet+? WHERE id=?",(t["amount"],t["uid"]))
            con.execute("""
                UPDATE deposit_sessions
                SET status='APPROVED'
                WHERE id=CAST(substr(?,instr(?,'-S')+2) AS INTEGER)
            """,(t["reference"],t["reference"]))
            award=True
        con.execute("UPDATE transactions SET status='APPROVED' WHERE id=?",(tid,))
    elif action=="reject":
        if t["kind"]=="WITHDRAW":
            con.execute("UPDATE users SET balance=balance+? WHERE id=?",(t["amount"],t["uid"]))
        if t["kind"]=="DEPOSIT":
            con.execute("""
                UPDATE deposit_sessions
                SET status='REJECTED'
                WHERE id=CAST(substr(?,instr(?,'-S')+2) AS INTEGER)
            """,(t["reference"],t["reference"]))
        con.execute("UPDATE transactions SET status='REJECTED' WHERE id=?",(tid,))
    con.commit(); con.close()
    if award:
        referral_deposit_commission(t["uid"],t["amount"],tid)
        award_referral_points(t["uid"])
    return redirect(url_for("admin"))

@app.route("/admin/support/<int:uid>",methods=["POST"])
@admin_required
def admin_support(uid):
    msg=request.form.get("message","").strip()
    if msg:
        con=db(); con.execute("INSERT INTO support_messages(uid,sender,message,created_at) VALUES(?,?,?,?)",(uid,"MANAGER",msg,now())); con.commit(); con.close()
    return redirect(url_for("admin"))

@app.route("/admin/announcement",methods=["POST"])
@admin_required
def admin_announcement():
    title=(request.form.get("title") or "").strip()
    message=(request.form.get("message") or "").strip()
    if not title or not message:
        flash("Announcement title and message are required.","error")
        return redirect(url_for("admin"))
    con=db()
    con.execute(
        "INSERT INTO announcements(title,message,created_at,enabled) VALUES(?,?,?,1)",
        (title,message,now())
    )
    con.commit()
    con.close()
    flash("Announcement sent successfully.","success")
    return redirect(url_for("admin"))

@app.route("/admin/support/send",methods=["POST"])
@admin_required
def admin_support_send():
    try:
        uid=int(request.form.get("uid") or 0)
    except:
        uid=0
    message=(request.form.get("message") or "").strip()
    if not uid or not message:
        flash("Select a user and enter a message.","error")
        return redirect(url_for("admin"))
    con=db()
    if con.execute("SELECT 1 FROM users WHERE id=?",(uid,)).fetchone():
        con.execute(
            "INSERT INTO support_messages(uid,sender,message,created_at) VALUES(?,?,?,?)",
            (uid,"MANAGER",message,now())
        )
        con.commit()
        flash("Message sent to user.","success")
    con.close()
    return redirect(url_for("admin"))

@app.route("/admin/gift",methods=["POST"])
@admin_required
def admin_gift():
    try: amount=float(request.form.get("amount") or 0)
    except: amount=0
    if amount<=0: flash("Invalid gift amount.","error")
    else:
        code="HUT9-"+''.join(secrets.choice(string.ascii_uppercase+string.digits) for _ in range(8)); con=db(); con.execute("INSERT INTO gift_codes(code,amount) VALUES(?,?)",(code,amount)); con.commit(); con.close(); flash("Gift code created: "+code,"success")
    return redirect(url_for("admin"))

@app.route("/admin/user/<int:uid>/balance",methods=["POST"])
@admin_required
def admin_user_balance(uid):
    try: amount=float(request.form.get("amount") or 0)
    except: amount=0
    con=db()
    con.execute("UPDATE users SET balance=? WHERE id=?",(amount,uid))
    con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"BALANCE_EDIT",f"User {uid} balance set to {amount}",now()))
    con.commit(); con.close()
    flash("User balance updated.","success")
    return redirect(url_for("admin"))

@app.route("/admin/user/<int:uid>/block",methods=["POST"])
@admin_required
def admin_user_block(uid):
    con=db()
    con.execute("UPDATE users SET is_blocked=1 WHERE id=?",(uid,))
    con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"USER_BLOCK",f"User {uid} blocked",now()))
    con.commit(); con.close()
    flash("User blocked.","success")
    return redirect(url_for("admin"))

@app.route("/admin/user/<int:uid>/unblock",methods=["POST"])
@admin_required
def admin_user_unblock(uid):
    con=db()
    con.execute("UPDATE users SET is_blocked=0 WHERE id=?",(uid,))
    con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"USER_UNBLOCK",f"User {uid} unblocked",now()))
    con.commit(); con.close()
    flash("User unblocked.","success")
    return redirect(url_for("admin"))

@app.route("/admin/user/<int:uid>/reset-password",methods=["POST"])
@admin_required
def admin_reset_password(uid):
    password=request.form.get("password","").strip()
    if len(password)<4:
        flash("Password must be at least 4 characters.","error")
        return redirect(url_for("admin"))
    con=db()
    con.execute("UPDATE users SET password=? WHERE id=?",(pw_hash(password),uid))
    con.execute("UPDATE password_requests SET status=? WHERE uid=?",( "RESOLVED",uid))
    con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"PASSWORD_RESET",f"Password reset for user {uid}",now()))
    con.commit(); con.close()
    flash("Password reset successfully.","success")
    return redirect(url_for("admin"))

@app.route("/admin/gift/create",methods=["POST"])
@admin_required
def admin_gift_create():
    try:
        amount=float(request.form.get("amount") or 0)
        max_uses=int(request.form.get("max_uses") or 1)
    except:
        amount=0
        max_uses=1
    code=request.form.get("code","").strip().upper()
    if not code:
        code="HUT9-"+"".join(secrets.choice(string.ascii_uppercase+string.digits) for _ in range(8))
    if amount<=0 or max_uses<1:
        flash("Enter a valid reward amount and claim limit.","error")
        return redirect(url_for("admin"))
    con=db()
    exists=con.execute("SELECT 1 FROM gift_codes WHERE code=?",(code,)).fetchone()
    if exists:
        con.close()
        flash("That gift code already exists.","error")
        return redirect(url_for("admin"))
    con.execute("INSERT INTO gift_codes(code,amount,max_uses,enabled) VALUES(?,?,?,1)",(code,amount,max_uses))
    con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"GIFT_CREATE",f"{code} UGX {amount} limit {max_uses}",now()))
    con.commit(); con.close()
    flash("Gift code created successfully.","success")
    return redirect(url_for("admin"))

@app.route("/admin/gift/<code>/toggle",methods=["POST"])
@admin_required
def admin_gift_toggle(code):
    con=db()
    g=con.execute("SELECT enabled FROM gift_codes WHERE code=?",(code,)).fetchone()
    if g:
        new=0 if g["enabled"] else 1
        con.execute("UPDATE gift_codes SET enabled=? WHERE code=?",(new,code))
        con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"GIFT_TOGGLE",f"{code} enabled={new}",now()))
        con.commit()
    con.close()
    return redirect(url_for("admin"))

@app.route("/admin/gift/<code>/edit",methods=["POST"])
@admin_required
def admin_gift_edit(code):
    try:
        amount=float(request.form.get("amount") or 0)
        max_uses=int(request.form.get("max_uses") or 1)
    except:
        amount=0
        max_uses=1
    if amount<=0 or max_uses<1:
        flash("Invalid gift-code settings.","error")
        return redirect(url_for("admin"))
    con=db()
    con.execute("UPDATE gift_codes SET amount=?,max_uses=? WHERE code=?",(amount,max_uses,code))
    con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"GIFT_EDIT",f"{code} amount={amount} limit={max_uses}",now()))
    con.commit(); con.close()
    flash("Gift code updated.","success")
    return redirect(url_for("admin"))

@app.route("/admin/manager/edit",methods=["POST"])
@admin_required
def admin_manager_edit():
    mid=request.form.get("id","").strip()
    name=request.form.get("name","").strip()
    phone=request.form.get("phone","").strip()
    role=request.form.get("role","KEILA Manager").strip()
    avatar=request.form.get("avatar","👤").strip() or "👤"
    if not mid or not name or not phone:
        flash("Manager name and phone are required.","error")
        return redirect(url_for("admin"))
    con=db()
    old=con.execute("SELECT phone FROM managers WHERE id=?",(mid,)).fetchone()
    con.execute("UPDATE managers SET name=?,phone=?,role=?,avatar=? WHERE id=?",(name,phone,role,avatar,mid))
    if old and old["phone"]!=phone:
        con.execute("UPDATE users SET manager_phone=? WHERE manager_phone=?",(phone,old["phone"]))
    con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"MANAGER_EDIT",f"Manager {mid} edited",now()))
    con.commit(); con.close()
    flash("Manager updated.","success")
    return redirect(url_for("admin"))

@app.route("/admin/manager/<mid>/toggle",methods=["POST"])
@admin_required
def admin_manager_toggle(mid):
    con=db()
    m=con.execute("SELECT enabled FROM managers WHERE id=?",(mid,)).fetchone()
    if m:
        con.execute("UPDATE managers SET enabled=? WHERE id=?",(0 if m["enabled"] else 1,mid))
        con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"MANAGER_TOGGLE",f"Manager {mid}",now()))
        con.commit()
    con.close()
    return redirect(url_for("admin"))

@app.route("/admin/user/<int:uid>/admin",methods=["POST"])
@admin_required
def admin_user_admin(uid):
    value=1 if request.form.get("value")=="1" else 0
    if uid==current_user()["id"] and value==0:
        flash("You cannot remove your own admin access.","error")
        return redirect(url_for("admin"))
    con=db()
    con.execute("UPDATE users SET is_admin=? WHERE id=?",(value,uid))
    con.execute("INSERT INTO admin_activity(admin_uid,action,details,created_at) VALUES(?,?,?,?)",(current_user()["id"],"ADMIN_ACCESS",f"User {uid} admin={value}",now()))
    con.commit(); con.close()
    flash("Admin access updated.","success")
    return redirect(url_for("admin"))

@app.route("/admin/gift/<code>/claims")
@admin_required
def admin_gift_claims(code):
    con=db()
    claims=con.execute("SELECT gc.*,u.phone,u.display_name FROM gift_code_claims gc LEFT JOIN users u ON u.id=gc.uid WHERE gc.code=? ORDER BY gc.id DESC",(code,)).fetchall()
    con.close()
    return render_template("admin_gift_claims.html",code=code,claims=claims)

@app.route("/admin/activity")
@admin_required
def admin_activity():
    con=db()
    activity=con.execute("SELECT a.*,u.phone FROM admin_activity a LEFT JOIN users u ON u.id=a.admin_uid ORDER BY a.id DESC LIMIT 200").fetchall()
    con.close()
    return render_template("admin_activity.html",activity=activity)

@app.route("/admin/create")
def admin_create():
    phone=os.environ.get("ADMIN_PHONE"); password=os.environ.get("ADMIN_PASSWORD")
    if not phone or not password: return "Set ADMIN_PHONE and ADMIN_PASSWORD environment variables first.",400
    con=db(); exists=con.execute("SELECT 1 FROM users WHERE phone=?",(phone,)).fetchone()
    if not exists: con.execute("INSERT INTO users(phone,password,invite_code,created_at,is_admin) VALUES(?,?,?,?,1)",(phone,pw_hash(password),make_code(con),now()))
    else: con.execute("UPDATE users SET is_admin=1,password=? WHERE phone=?",(pw_hash(password),phone))
    con.commit(); con.close(); return "Admin account ready."

init_db()
if __name__=="__main__": app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)),debug=False)

# Cloudflare Python Worker entrypoint. Keeping this in the same file as the Flask
# application avoids a sibling-module lookup during Cloudflare's startup snapshot.
try:
    from workers import WorkerEntrypoint, wsgi
except ImportError:
    WorkerEntrypoint = None
    wsgi = None

if WorkerEntrypoint is not None:
    class Default(WorkerEntrypoint):
        async def fetch(self, request):
            return await wsgi.fetch(app, request, self.env)

