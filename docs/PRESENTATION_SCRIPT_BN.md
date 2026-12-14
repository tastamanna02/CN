# NetChat — সম্পূর্ণ প্রজেক্ট ডকুমেন্টেশন ও ১০ মিনিটের প্রেজেন্টেশন স্ক্রিপ্ট (ম্যামকে বোঝানোর জন্য)

এই ডকুমেন্টটি এমনভাবে সাজানো হয়েছে যাতে আপনি **সর্বোচ্চ ১০ মিনিটে** পুরো **NetChat** প্রজেক্টের ফিচার, টেকনোলজি এবং **Computer Networking-এর প্রতিটি কনসেপ্ট (কোনটা, কোথায়, এবং কেন ব্যবহার করা হয়েছে)** ম্যামকে সহজ ও সাবলীলভাবে বুঝিয়ে বলতে পারেন।

---

## অংশ ১: প্রজেক্ট ওভারভিউ ও টেকনোলজি স্ট্যাক

### প্রজেক্টটি কী?
**NetChat** হলো একটি **Privacy-first, Real-time Chat & File Transfer Web + Terminal Application**, যা মূলত **Computer Networking**-এর প্র্যাকটিক্যাল কনসেপ্টগুলো (Raw TCP Socket, Framing, Threading, Hybrid Encryption, Error Control, Flow/Rate Control, Heartbeat, এবং OSI/TCP-IP Layers) সরাসরি দেখানোর জন্য তৈরি।

### কী কী টেকনোলজি ব্যবহার করা হয়েছে?
- **Backend Web + WebSocket:** Python 3.11+, `FastAPI`, `uvicorn` (`--workers 1`)
- **Raw TCP Server & Client:** Python built-in `socket` (`AF_INET`, `SOCK_STREAM`) + `threading`
- **Database (Dual Backend):** লোকাল ডেভেলপমেন্টে **SQLite** (`netchat.db`, WAL mode), এবং ক্লাউড (Render)-এ পারসিস্টেন্সের জন্য **PostgreSQL (Neon)** (`psycopg` + `psycopg_pool`)
- **Security & Cryptography:** `cryptography` লাইব্রেরি (Backend) + **Web Crypto API** (Browser), `hashlib.scrypt` পাসওয়ার্ড হ্যাশিং, SHA-256 সেশন/ইনভাইট টোকেন
- **Frontend:** Vanilla `HTML5`, `CSS3` (Light/Dark থিম), Vanilla `JavaScript` (কোনো ভারী ফ্রেমওয়ার্ক ছাড়াই)

---

## অংশ ২: প্রজেক্টের সব ফিচার (একনজরে)

1. **Privacy-First Account & Contact System:**
   - নতুন অ্যাকাউন্ট সম্পূর্ণ খালি থাকে (কোনো গ্লোবাল ইউজার লিস্ট বা অটো-জয়েন `#general` রুম নেই)।
   - ইউজারনেম DB-তে **Unique Index** (`NFKC + casefold + ASCII`) দিয়ে লক করা।
   - Exact username সার্চ (`anyone_with_username` বা `invite_only`), Contact Request (Accept/Decline/Cancel), Block, এবং **Invite Link + QR Code** (ব্রাউজারে ক্যামেরা দিয়ে স্ক্যান বা পেস্ট)।
2. **Cross-Platform Real-Time Chat (Browser + Terminal):**
   - ব্রাউজার (**WebSocket**) এবং টার্মিনাল (`python -m clients.tcp_client`, **Raw TCP Socket**) একই রুমে ও প্রাইভেট চ্যাটে একসাথে কথা বলতে পারে।
   - **Reply to message** (হোভার/মেনু/মোবাইল সোয়াইপ), **Optimistic Send** ও ডেলিভারি/রিড টিক (`Sent` ১ টিক, `Delivered` ২ গ্রে টিক, `Read` ২ অ্যাকসেন্ট টিক), **Typing Indicator**, Unread কাউন্ট ও ডিভাইডার।
3. **Stop-and-Wait Chunked File Transfer:**
   - ব্রাউজার বা টার্মিনাল থেকে ফাইল পাঠানো যায় (1024-byte চাঙ্ক, প্রতি চাঙ্কে CRC32 চেকসাম, ACK/NACK, রিট্রাই, এবং শেষে SHA-256 ভেরিফিকেশন)।
   - ডেমোর জন্য **"Corrupt chunk (debug)"** বাটন আছে—যা ইচ্ছে করে একটি বাইট নষ্ট করে `NACK -> Retry` লাইভ দেখায়।
4. **Live Network Diagnostics Drawer (`Network` বাটন):**
   - **Sockets ট্যাব:** লাইভ `01 socket()` থেকে `07 close()` পর্যন্ত প্রতিটি OS কল + `BACKLOG`, `ENCODING`, `THREADS`, `PORT`।
   - **Protocol ট্যাব:** লাইভ কাঁচা JSON ফ্রেম (`Pause/Resume` সহ)।
   - **Layers ট্যাব:** যেকোনো মেসেজ বাবলে ক্লিক করলে **Application → Transport → Network → Link** লেয়ারের আসল ডেটা দেখায়।
5. **Role-Based Admin Panel (`/admin`):**
   - ৪টি রোল: `user`, `moderator`, `admin`, `owner` (সার্ভার-সাইড DB চেক + RBAC ম্যাট্রিক্স)।
   - **গোপনীয়তার নিয়ম:** অ্যাডমিন কখনো প্রাইভেট বা গ্রুপ মেসেজের টেক্সট দেখতে পারে না—শুধু ইউজার রিপোর্ট করা মেসেজের সিঙ্গেল স্ন্যাপশট ছাড়া।
   - Overview চার্ট, User Management (Suspend/Ban/Force-Logout/Reset Link/Soft Delete), Reports Queue, Groups, Live Network + IP/CIDR Block, Security (10-fail auto-lock), Announcements, System Settings (`maintenance_mode`, `registration_open`), এবং **Append-only Hash-Chained Audit Log** (`/verify` সহ)।

---

## অংশ ৩: নেটওয়ার্কিং-এর কোন কনসেপ্ট কোথায় ও কেন ব্যবহার করা হয়েছে?

ম্যামকে বোঝানোর সময় প্রতিটি ফিচারের পেছনের **Networking Reason** এভাবে বলবেন:

### ১. 1-to-1 Conversation (Unicast) বনাম Group (Multicast) বনাম Announcement (Broadcast)
- **1-to-1 Chat (DM):** এখানে **Unicast / Point-to-Point Routing** ব্যবহার করা হয়েছে। সার্ভার `dm:<userA>:<userB>` কী ব্যবহার করে মেসেজটি শুধু নির্দিষ্ট ২ জন (যারা accepted contact এবং কেউ কাউকে block করেনি) তাদের সকেট/ওয়েবসকেটে পাঠায়। **কেন?** যাতে নেটওয়ার্কে অপ্রয়োজনীয় ব্রডকাস্ট না হয় এবং প্রাইভেসি শতভাগ বজায় থাকে।
- **Group Chat (Many-to-Many):** এখানে **Application-Layer Multicast** ব্যবহার হয়েছে—সার্ভার `room_members` টেবিল দেখে শুধু বর্তমান মেম্বারদের কানেকশনে প্যাকেট ফরওয়ার্ড করে।
- **System Announcement (One-to-Many):** এখানে **Broadcast** (`broadcast_all`) ব্যবহার করে সার্ভার সব কানেক্টেড ক্লায়েন্টকে একবারে নোটিশ পাঠায়।

### ২. কেন WebSocket এবং Raw TCP দুটোই রাখা হয়েছে?
- ব্রাউজারের জাভাস্ক্রিপ্ট সিকিউরিটি স্যান্ডবক্সের কারণে **সরাসরি Raw TCP Socket খুলতে পারে না**; ব্রাউজার শুধু HTTP/WebSocket (`ws://` / `wss://`) চালাতে পারে।
- তাই টার্মিনাল ক্লায়েন্ট (`clients/tcp_client.py`) সরাসরি **Raw TCP (`AF_INET`, `SOCK_STREAM`, port `55555`)** ব্যবহার করে, আর ব্রাউজার **WebSocket (`/ws`)** ব্যবহার করে। সার্ভারের `ChatHub` `asyncio.run_coroutine_threadsafe` দিয়ে দুটোকে এক জায়গায় যুক্ত করে।

### ৩. TCP Byte-Stream Framing (`\n`-delimited JSON + `LineReader`)
- **সমস্যা:** TCP হলো একটি **continuous byte stream**—এর কোনো মেসেজ বাউন্ডারি নেই। পরপর ২টি মেসেজ পাঠালে `recv(1024)` দুটোকে একসাথে জোড়া লাগিয়ে পেতে পারে, অথবা বড় মেসেজ ভেঙে ২ বারে আসতে পারে।
- **সমাধান:** প্রতিটি JSON মেসেজ UTF-8 এনকোড করে শেষে `\n` (newline) যোগ করা হয়, এবং `LineReader` বাফার করে `\n` না পাওয়া পর্যন্ত অপেক্ষা করে।

### ৪. Encryption: কোনটা এবং কেন? (Hybrid RSA-2048 + AES-256-GCM + TLS)
- **আমরা কী ব্যবহার করেছি:** **Hybrid Encryption** — **RSA-2048 (OAEP SHA-256)** + **AES-256-GCM** (এবং ব্রাউজারে প্রোডাকশনে **HTTPS/WSS TLS**)।
- **কেন শুধু RSA ব্যবহার করিনি?** RSA হলো Asymmetric Encryption—এটি অনেক স্লো এবং খুব ছোট সাইজের ডেটা ছাড়া এনক্রিপ্ট করতে পারে না।
- **কেন Hybrid?** হ্যান্ডশেকের সময় (`hello` → `key`) শুধু **৩২-বাইটের AES-256 সেশন কী** আদান-প্রদানের জন্য **RSA-2048** ব্যবহার করা হয়। এরপর সব চ্যাট মেসেজ **AES-256-GCM** দিয়ে এনক্রিপ্ট হয়, যেখানে প্রতিটি মেসেজের জন্য **নতুন ১২-বাইট র‍্যান্ডম Nonce** তৈরি হয় (কখনো `(key, nonce)` রি-ইউজ হয় না)। এতে স্পিডও পাওয়া যায়, আবার Confidentiality ও Integrity দুটোই নিশ্চিত হয়।

### ৫. Error Control & Reliable Transfer (CRC32 + Stop-and-Wait ARQ + SHA-256)
- **CRC32 (`zlib.crc32`):** প্রতিটি চ্যাট ও ফাইল চাঙ্কে ৩২-বিট CRC চেকসাম থাকে। ট্রানজিটে ১ বিটও নষ্ট হলে সার্ভার `CRC mismatch` ধরে প্যাকেট ড্রপ করে বা `NACK` পাঠায়।
- **Stop-and-Wait ARQ:** ফাইল ১০২৪-বাইটের চাঙ্কে ভাগ হয় (`file_start` → `file_chunk` → `file_ack` → `file_end`)। প্রতিটি চাঙ্ক পাঠিয়ে ২ সেকেন্ড `ACK`-এর জন্য অপেক্ষা করে; না পেলে বা `NACK` পেলে রিট্রান্সমিট করে। শেষে পুরো ফাইলের **SHA-256** মিলিয়ে নেওয়া হয়।

### ৬. Heartbeat, Keep-Alive & Latency (RTT)
- যদি কোনো ক্লায়েন্টের ইন্টারনেট হঠাৎ কেটে যায় (TCP `FIN` না পাঠিয়ে), সার্ভার যেন তাকে "Ghost connection" হিসেবে ধরে না রাখে সেজন্য প্রতি **১০ সেকেন্ডে** `ping` পাঠায় এবং `pong` আসলে **RTT Latency (ms)** হিসাব করে। **২০ সেকেন্ড** `pong` না এলে কানেকশন ক্লোজ (`ping timeout`) করে দেয়।

### ৭. Congestion / Rate Control & Simple QoS
- **Token Bucket Rate Limiter:** প্রতি ক্লায়েন্টের জন্য প্রতি সেকেন্ডে সর্বোচ্চ ৫টি মেসেজ (`RATE_LIMIT_PER_SEC=5`) ও সর্বোচ্চ ৫০০ অক্ষর (`MAX_MESSAGE_LEN=500`) অনুমোদিত।
- **QoS Priority:** `ping` হার্টবিট এবং `admin` কমান্ডগুলো রেট-লিমিট বাইপাস করে, যাতে চ্যাট স্প্যাম হলেও কন্ট্রোল ট্র্যাফিক বন্ধ না হয়।

---

## অংশ ৪: ১০ মিনিটের লাইভ প্রেজেন্টেশন স্ক্রিপ্ট (সময় ধরে)

> **প্রস্তুতি:** শুরু করার আগে ব্রাউজারে ২টি ট্যাব/প্রোফাইল (একটিতে `netchat_owner` লগইন, আরেকটিতে সাধারণ ইউজার) এবং একটি টার্মিনালে `python -m clients.tcp_client` রেডি রাখুন।

### [০:০০ – ১:৩০] ভূমিকা ও আর্কিটেকচার (Introduction)
> *"আসসালামু আলাইকুম ম্যাম। আমার প্রজেক্টের নাম **NetChat**—এটি একটি রিয়েল-টাইম চ্যাট এবং ফাইল ট্রান্সফার অ্যাপ্লিকেশন, যেখানে Computer Networking-এর মূল কনসেপ্টগুলো সরাসরি ইমপ্লিমেন্ট করা হয়েছে। এর সবচেয়ে বড় বিশেষত্ব হলো—এখানে **একটাই সেন্ট্রাল সার্ভার (`ChatHub`)**, কিন্তু ক্লায়েন্ট দুই ধরনের: ওয়েব ব্রাউজার চলে **WebSocket (`/ws`)** দিয়ে, আর টার্মিনাল ক্লায়েন্ট চলে সরাসরি **Raw TCP Socket (port `55555`)** দিয়ে—এবং দুই পক্ষই একই চ্যাট রুমে লাইভ কথা বলতে পারে।"*

### [১:৩০ – ৩:৩০] সকেট লাইফসাইকেল ও থ্রেডিং (Live Demo: TCP + Network Drawer)
- ব্রাউজারে **Network** বাটন ক্লিক করে **Sockets** ট্যাব খুলুন।
- এবার টার্মিনালে `python -m clients.tcp_client` দিয়ে লগইন করুন।
> *"ম্যাম, এখানে দেখুন—টার্মিনাল ক্লায়েন্ট কানেক্ট করার সাথে সাথে আমাদের Network drawer-এ OS-এর আসল সকেট স্টেপগুলো লাইভ দেখাচ্ছে: `01 socket(AF_INET, SOCK_STREAM)`, `02 bind()`, `03 listen(backlog=5)`, `04 accept()`, `05 recv()`, `06 send()`, `07 close()`। যেহেতু TCP একটি unframed byte stream, তাই মেসেজ যাতে জোড়া না লাগে সেজন্য আমরা `\n`-delimited JSON framing (`LineReader`) ব্যবহার করেছি। আর প্রতি TCP ক্লায়েন্টের জন্য একটি করে daemon thread চলে, যা `threading.Lock` ও `asyncio.run_coroutine_threadsafe` দিয়ে ব্রাউজারের সাথে সিঙ্ক হয়।"*

### [৩:৩০ – ৫:৩০] কমিউনিকেশন মডেল ও মডার্ন চ্যাট UX
- ব্রাউজার ও টার্মিনাল থেকে **1-to-1 DM** এবং **Private Group**-এ মেসেজ পাঠান (`TCP` ট্যাগ, Reply, ডাবল-টিক Read Receipt, এবং Typing indicator দেখান)।
> *"ম্যাম, আমাদের সিস্টেমটা privacy-first: কোনো গ্লোবাল ইউজার লিস্ট নেই। 1-to-1 চ্যাটে আমরা **Unicast** রাউটিং ব্যবহার করেছি (শুধু accepted ও unblocked কন্টাক্টদের মধ্যে); গ্রুপ চ্যাটে **Multicast** (শুধু রুম মেম্বারদের মধ্যে); আর অ্যাডমিন অ্যানাউন্সমেন্টে **Broadcast** ব্যবহার করেছি। এখানে মেসেজে রিপ্লাই, টাইপিং ইন্ডিকেটর (৩ সেকেন্ডে থ্রটলড), এবং ডেলিভারি/রিড রিসিপ্ট (১ টিক → ২ গ্রে টিক → ২ গ্রিন/টিল টিক) সবই সার্ভার থেকে প্রাইভেসি মেনেই চলে।"*

### [৫:৩০ – ৭:৩০] এনক্রিপশন, এরর কন্ট্রোল ও ফাইল ট্রান্সফার (সবচেয়ে জরুরি অংশ)
1. **Encryption & Layers ট্যাব:** একটি মেসেজ বাবলে ক্লিক করে Network Drawer-এর **Layers** ট্যাব দেখান, আর **Protocol** ট্যাবে `enc: true, nonce, ct, crc` দেখান।
> *"ম্যাম, আমরা এখানে **Hybrid Encryption** ব্যবহার করেছি। কানেক্ট হওয়ার সময় সার্ভার তার **RSA-2048** পাবলিক কী পাঠায়, আর ব্রাউজার Web Crypto API দিয়ে একটি **AES-256-GCM** সেশন কী বানিয়ে RSA-OAEP দিয়ে এনক্রিপ্ট করে পাঠায়। এরপর প্রতিটি মেসেজ নতুন ১২-বাইট র‍্যান্ডম Nonce সহ AES-GCM দিয়ে এনক্রিপ্ট হয়—তাই Protocol ট্যাবে মূল লেখা নয়, শুধু ciphertext দেখা যায়। আর মেসেজে ক্লিক করলে Layers ট্যাবে L7 (Application) থেকে L2 (Link) পর্যন্ত প্যাকেটের আসল মেটাডাটা দেখা যায়।"*
2. **File Transfer + Corrupt Chunk Demo:** অ্যাটাচ বাটনে ক্লিক করে একটি ছোট ফাইল সিলেক্ট করুন এবং প্রগ্রেস বারে **Corrupt chunk (debug)** টিক দিন।
> *"ফাইল ট্রান্সফারে আমরা **Stop-and-Wait ARQ** ইমপ্লিমেন্ট করেছি। ফাইল ১০২৪-বাইটের চাঙ্কে ভাগ হয়ে প্রতি চাঙ্কে **CRC32** সহ যায়। দেখুন—আমি ইচ্ছে করে একটি চাঙ্ক করাপ্ট করায় সার্ভার `NACK (CRC mismatch)` পাঠিয়েছে, ক্লায়েন্ট সাথে সাথে সেটি রিট্রাই করে পাঠিয়েছে, এবং শেষে **SHA-256** হ্যাশ মিলিয়ে ফাইল সেভ করেছে।"*

### [৭:৩০ – ৯:০০] সিকিউরিটি, অ্যাডমিন প্যানেল ও ক্লাউড পারসিস্টেন্স
- `/admin` প্যানেল খুলে **Overview**, **Network (IP Blocks)**, **Reports**, এবং **Audit Log → Verify integrity** ক্লিক করে দেখান।
> *"ম্যাম, আমাদের Admin Panel পুরোপুরি RBAC-ভিত্তিক (`user`, `moderator`, `admin`, `owner`)। প্রাইভেসির জন্য অ্যাডমিন কোনো ইউজারের চ্যাট টেক্সট পড়তে পারে না—শুধু ইউজার রিপোর্ট করা সিঙ্গেল মেসেজের স্ন্যাপশট ছাড়া। প্রতিটি অ্যাডমিন অ্যাকশন **SHA-256 hash-chained `admin_audit`** টেবিলে সেভ হয় (যেখানে UPDATE/DELETE ট্রিগার দিয়ে ব্লক করা), এবং **Verify integrity** বাটনে ক্লিক করলে পুরো চেইন ভেরিফাই হয়। এছাড়া Render-এ হোস্টিংয়ের জন্য আমরা **Neon PostgreSQL** যুক্ত করেছি যাতে সার্ভার রিস্টার্ট হলেও ডেটা হারিয়ে না যায়।"*

### [৯:০০ – ১০:০০] সমাপ্তি ও Q&A
> *"সংক্ষেপে, NetChat দেখায় কীভাবে Application Layer-এর একটি মডার্ন চ্যাট ও ফাইল-শেয়ারিং অ্যাপের নিচে Raw TCP Sockets, Framing, Threading, Hybrid Cryptography, Error Control (CRC32/ARQ), Rate Limiting/QoS এবং Heartbeat কাজ করে। ধন্যবাদ ম্যাম—আপনার কোনো প্রশ্ন থাকলে বলুন।"*

---

## অংশ ৫: ম্যামের সম্ভাব্য প্রশ্ন ও ছোট উত্তর (Quick Viva Cheat-Sheet)

1. **প্রশ্ন:** *ব্রাউজার কি সরাসরি ৫৫৫৫৫ পোর্টে TCP কানেক্ট করে?*
   **উত্তর:** না ম্যাম, ব্রাউজার সিকিউরিটির কারণে raw TCP খুলতে দেয় না; তাই ব্রাউজার WebSocket (`/ws`) ব্যবহার করে এবং সার্ভারের ভেতরে `ChatHub` WebSocket আর TCP টার্মিনাল ক্লায়েন্টকে একসাথে যুক্ত করে।
2. **প্রশ্ন:** *শুধু RSA বা শুধু AES ব্যবহার না করে দুটোই কেন?*
   **উত্তর:** RSA স্লো এবং বড় ডেটা এনক্রিপ্ট করতে পারে না, তাই RSA শুধু হ্যান্ডশেকে AES কী এক্সচেঞ্জ করতে ব্যবহার হয়; আর মূল চ্যাট মেসেজের জন্য দ্রুত ও নিরাপদ AES-256-GCM ব্যবহার হয়।
3. **প্রশ্ন:** *কেউ কেব্‌ল খুলে ফেললে বা ক্র্যাশ করলে সার্ভার কীভাবে বুঝবে?*
   **উত্তর:** আমাদের হার্টবিট প্রতি ১০ সেকেন্ডে `ping` পাঠায়; ২০ সেকেন্ডে `pong` না এলে সার্ভার `ping timeout` দিয়ে সকেট বন্ধ করে দেয় এবং কন্টাক্টদের offline আপডেট পাঠায়।
4. **প্রশ্ন:** *TCP-তে `\n` ফ্রেমিং না দিলে কী হতো?*
   **উত্তর:** TCP-তে কোনো মেসেজ বাউন্ডারি নেই, তাই পরপর দুটি JSON একসাথে জোড়া লেগে `JSONDecodeError` হতো অথবা বড় মেসেজ ভেঙে অর্ধেক আসত।
5. **প্রশ্ন:** *স্প্যামিং করলে সার্ভার ক্র্যাশ করবে না?*
   **উত্তর:** না—প্রতি কানেকশনে Token Bucket (৫ মেসেজ/সেকেন্ড) এবং `MAX_MESSAGE_LEN=500` আছে, তবে `ping` ও অ্যাডমিন কমান্ডগুলো QoS প্রায়োরিটির কারণে ব্লক হয় না।

---

## অংশ ৬: কোন নেটওয়ার্কিং কনসেপ্ট কোন ফোল্ডার, ফাইল ও লাইনে আছে (Code Map)

ম্যাম যদি বলেন **"কোড দেখাও তো এটা কোথায় লিখেছো?"**, তখন সরাসরি নিচের ফাইল ও লাইন নম্বর ওপেন করবেন:

| নেটওয়ার্কিং কনসেপ্ট | ফোল্ডার ও ফাইল | লাইন নম্বর | কী কাজ করছে (কেন ইউজ করা হয়েছে) |
|---|---|---|---|
| **Raw TCP Socket (`socket`, `bind`, `listen`)** | `app/tcp_server.py` | **L184–L205** (`create_server_socket`) | IPv4 (`AF_INET`) TCP (`SOCK_STREAM`) সকেট তৈরি করে `0.0.0.0:55555`-এ `bind` ও `listen(backlog)` করে। |
| **TCP `accept()` + Thread-per-Client** | `app/tcp_server.py` | **L80–L170** (`receive`) | ক্লায়েন্টের TCP 3-way handshake অ্যাকসেপ্ট করে, IP ব্লক চেক করে, এবং প্রতিটি ক্লায়েন্টের জন্য আলাদা `threading.Thread` চালু করে। |
| **TCP `recv()` + Disconnect Cleanup** | `app/tcp_server.py` | **L25–L57** (`handle`) | ১০২৪ বাইট করে ডেটা পড়ে `LineReader`-এ দেয়; ক্লায়েন্ট ডিসকানেক্ট/ক্র্যাশ করলে `finally`-তে `close()` করে। |
| **TCP Terminal Client (`recv`/`send`)** | `clients/tcp_client.py` | **L191–L270** (`receive`) | টার্মিনাল ক্লায়েন্টের রিসিভ লুপ, কী এক্সচেঞ্জ, এনক্রিপ্টেড মেসেজ ডিক্রিপ্ট ও ডিসপ্লে করে। |
| **WebSocket + Asyncio/Thread Bridge** | `app/main.py` | **L72–L155** (`_make_ws_sender`, `websocket_endpoint`) | ব্রাউজার `/ws` হ্যান্ডেল করে ও `asyncio.run_coroutine_threadsafe` দিয়ে TCP থ্রেডের মেসেজ ব্রাউজারে পাঠায়। |
| **TCP Byte-Stream Framing (`\n` + `LineReader`)** | `app/protocol.py` | **L35–L60** (`LineReader`) | TCP বাইট স্ট্রিম থেকে `\n` দিয়ে আলাদা JSON মেসেজ ফ্রেম বের করে, যাতে মেসেজ জোড়া বা ভেঙে না যায়। |
| **CRC32 Error Detection** | `app/protocol.py` | **L12–L23** (`compute_crc32`, `verify_crc32`) | প্রতিটি চ্যাট মেসেজের UTF-8 বাইটে ৩২-বিট CRC চেকসাম তৈরি ও যাচাই করে। |
| **1-to-1 Unicast (Private DM)** | `app/hub.py` | **L409–L490** (`send_private_message`) | শুধু accepted ও unblocked দুই কন্টাক্টের মধ্যে প্রাইভেট মেসেজ ডেলিভারি করে। |
| **Many-to-Many Multicast (Groups)** | `app/hub.py` | **L238–L260** (`send_to_room_members`) | শুধু `room_members` টেবিলের বর্তমান মেম্বারদের কাছেই গ্রুপ মেসেজ পাঠায়। |
| **One-to-Many Broadcast (Announcements)** | `app/hub.py` | **L142–L155** (`broadcast_all`) | সিস্টেম অ্যানাউন্সমেন্ট সব কানেক্টেড ক্লায়েন্টের কাছে একসাথে পাঠায়। |
| **Typing Throttle (3s) & Auto-Expire (5s)** | `app/hub.py` | **L984–L1060** (`_handle_typing`) | টাইপিং ইভেন্ট ৩ সেকেন্ডে থ্রটল করে, প্রাইভেসি টগল চেক করে ও ৫ সেকেন্ড পর অটো-স্টপ পাঠায়। |
| **Heartbeat (`ping`/`pong`, RTT, 20s Timeout)** | `app/hub.py` | **L1088–L1135** (`heartbeat_tick`) | ১০ সেকেন্ডে `ping` পাঠায়, RTT (ms) মাপে, এবং ২০ সেকেন্ড `pong` না এলে ghost সকেট ক্লোজ করে। |
| **RSA-2048 OAEP + AES-256-GCM (Server)** | `app/crypto.py` | **L58–L107** (`decrypt_session_key`, `encrypt_aes_gcm`) | হ্যান্ডশেকের AES কী RSA-OAEP দিয়ে ডিক্রিপ্ট করে এবং প্রতিটি মেসেজ ফ্রেশ ১২-বাইট Nonce সহ AES-GCM-এ এনক্রিপ্ট করে। |
| **RSA-OAEP + AES-GCM (Browser Web Crypto)** | `static/app.js` | **L1363–L1408** (`performKeyExchange`, `encryptChatText`) | ব্রাউজার থেকে Web Crypto API দিয়ে RSA-OAEP কী এক্সচেঞ্জ ও AES-256-GCM এনক্রিপশন করে। |
| **Stop-and-Wait ARQ File Transfer (Server)** | `app/filetransfer.py` | **L51–L140** (`handle_start`, `handle_chunk`, `handle_end`) | ১০২৪-বাইট চাঙ্ক রিসিভ করে CRC32 যাচাই (`ACK`/`NACK`) করে ও শেষে SHA-256 মিলিয়ে ফাইল সেভ করে। |
| **Stop-and-Wait + Corrupt Chunk (Browser)** | `static/app.js` | **L1457–L1525** (`sendFileStopAndWait`) | ফাইল চাঙ্ক করে পাঠায়, ২ সেকেন্ড ACK অপেক্ষা করে, এবং Corrupt chunk টগলে NACK/Retry দেখায়। |
| **Token Bucket Rate Limit + QoS** | `app/ratelimit.py` | **L11–L55** (`TokenBucket`, `RateLimiter`) | প্রতি সেকেন্ডে ৫টি মেসেজে সীমাবদ্ধ রাখে; `ping` ও `admin` মেসেজ QoS প্রায়োরিটিতে ছাড় পায়। |
| **Live Socket Lifecycle Event Bus** | `app/netstats.py` | **L23–L60** (`record`, `subscribe`) | `01`–`07` সকেট ইভেন্ট মেমোরিতে ধরে রাখে ও `/ws/events`-এ লাইভ স্ট্রিম করে। |
| **OSI/TCP-IP Layers Inspector UI** | `static/app.js` | **L1409–L1445** (`renderLayersTab`) | কোনো মেসেজে ক্লিক করলে L7 (Application) → L4 (Transport) → L3 (IPv4) → L2 (Link) ডেটা দেখায়। |
| **Immutable Hash-Chained Audit Log** | `app/audit.py` | **L21–L105, L196–L230** (`_canonical_row_hash`, `verify_audit_chain`) | প্রতিটি অ্যাডমিন অ্যাকশন SHA-256 দিয়ে চেইন করে ও ট্যাম্পারিং হলে ভেঙে যাওয়া লিংক ধরে ফেলে। |

