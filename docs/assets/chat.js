/* AI Cowboy chat assistant.
   Built-in brain: knows every prompt, tool and tip on this site (no key, works offline).
   Questions outside the site go to real AI: your own worker (window.AICB_CHAT_API) if set,
   otherwise one tap sends the question to ChatGPT, Gemini or Perplexity. */
(() => {
  'use strict';
  const D = window.AICB;
  if (!D) return;
  const API = String(window.AICB_CHAT_API || '').trim();
  const STORE = 'aicb-chat-v1';
  const AVATAR = 'assets/icon.png';

  /* ---------------- helpers ---------------- */
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const pick = a => a[Math.floor(Math.random() * a.length)];
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const phone = () => innerWidth <= 600;

  // light markdown: paragraphs, **bold**, `code`, lists, links (all text escaped first)
  function md(text) {
    const inline = s => esc(s)
      .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
      .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
    const out = [];
    let list = null;
    for (const raw of String(text).replace(/```[a-z]*\n?/g, '').split('\n')) {
      const line = raw.trim();
      const ul = line.match(/^[-*•]\s+(.*)/), ol = line.match(/^\d+[.)]\s+(.*)/);
      if (ul || ol) {
        const tag = ul ? 'ul' : 'ol';
        if (!list || list.tag !== tag) { if (list) out.push(`</${list.tag}>`); list = {tag}; out.push(`<${tag}>`); }
        out.push(`<li>${inline((ul || ol)[1])}</li>`);
        continue;
      }
      if (list) { out.push(`</${list.tag}>`); list = null; }
      if (line) out.push(`<p>${inline(line)}</p>`);
    }
    if (list) out.push(`</${list.tag}>`);
    return out.join('');
  }

  const STOP = new Set(('a an the is are am to of for in on at and or with my me i you your it this that what which how can do does ' +
    'please pls plz give show tell need want some any about get make one me best good ' +
    'oru ente enik enikku ninte ee aa athu ithu aanu ano aano undo undu venam vende onnu enthu entha enthaanu engane ' +
    'evide cheyyan cheyyu cheyyam tharu tharo para parayu kittum kittumo pattumo ok okay').split(' '));
  const words = s => s.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter(Boolean);
  const keyWords = s => words(s).filter(w => !STOP.has(w) && w.length > 1);
  const has = (s, re) => re.test(s);
  // word match that ignores pieces inside other words ("ai" must not match "explain"), allows simple stems
  const wordSet = s => new Set(words(s));
  const hit = (set, w) => set.has(w) || (w.length >= 4 && [...set].some(h => h.length >= 4 && (h.startsWith(w) || w.startsWith(h))));

  /* ---------------- knowledge ---------------- */
  const TOOL_SYN = {
    Chat: ['chat', 'chatbot', 'ask', 'questions', 'question', 'write', 'writing', 'assistant', 'gpt', 'answer', 'answers'],
    Study: ['study', 'student', 'students', 'exam', 'notes', 'pdf', 'research', 'search', 'sources', 'slides', 'ppt',
      'presentation', 'homework', 'learn', 'learning', 'padikkan', 'padikkal', 'padippu', 'assignment', 'project'],
    Language: ['translate', 'translation', 'language', 'malayalam', 'english', 'camera', 'bhasha', 'meaning'],
    Design: ['design', 'image', 'images', 'photo', 'photos', 'picture', 'pic', 'poster', 'logo', 'background',
      'thumbnail', 'graphics', 'post', 'posts', 'banner', 'flyer'],
    Video: ['video', 'videos', 'reel', 'reels', 'edit', 'editing', 'editor', 'subtitles', 'captions', 'youtube', 'shorts'],
  };
  const TASK_SYN = {
    resume: /\b(resume|cv|biodata|bio data)\b/,
    interview: /\b(interview|hr round|mock)\b/,
    study: /\b(study|studies|lesson|chapter|topic|syllabus|class \d+|padikk\w*|explain .* for (class|student))\b/,
    business: /\b(business|shop|kada|offer|promote|promotion|marketing|sell|selling|customers?|bakery|boutique)\b/,
    email: /\b(e-?mail|mail|letter|leave|application)\b/,
    explain: /\b(explain|simple aayi|simple words|parents|grandparents)\b/,
  };
  const FAQ = [
    {k: 'free cost price money paisa charge pay payment subscription rupees', a:
      'Ee website **full free** aanu 🤠. Prompt maker, prompt library, tools list, daily tips: onnum pay cheyyenda, login um venda.\n\nListed AI tools-nu ellaam **free plan** undu, pakshe avarude free limits idakku maarum.'},
    {k: 'what prompt prompts meaning enthaanu define', a:
      'AI-yodu (ChatGPT, Gemini, Claude) nammal chodikkunna message aanu **prompt**.\n\nNalla prompt = nalla answer. Oru simple formula:\n- **Role**: "You are an expert career coach"\n- **Task**: entha venda ennu clear aayi\n- **Details**: ninte situation\n- **Format**: list, table, 5 points…\n\nEnte best trick: prompt-inte avasaanam "Before you answer, ask me 3 questions" add cheyyu. Answer 10x better aakum!'},
    {k: 'malayalam reply answer answers language bhasha manglish', a:
      'Yes! Prompt maker-il **"Reply in simple Malayalam"** tick cheythaal AI Malayalam-il answer tharum (technical words English-il thanne).\n\nNjan Manglish-um English-um manassilaakkum. Malayalam script-il type cheythaal-um kuzhappamilla.'},
    {k: 'how use site website guide start begin engane steps work', a:
      'Ee site 4 parts aanu:\n1. **Prompt maker**: task select cheyyu, 2 box fill cheyyu, Copy, then ChatGPT-il paste.\n2. **Prompt library**: 12 tested prompts, search cheyyam, category filter undu.\n3. **Free AI tools**: kaaryam anusarichu free tools.\n4. **Daily tips**: ella video tips-um step by step.\n\nAllenkil enne chodichaal mathi, njan cheythu tharaam! 😄'},
    {k: 'safe safety privacy data password otp bank personal private secure', a:
      'Important safety rules 🔒:\n- AI-il **password, OTP, bank details, Aadhaar number** orikkalum type cheyyaruthu.\n- AI answers chilappol thettaayirikkum: important kaaryangal (health, money, law) verify cheyyuka.\n- Ee chat ninte phone-il maathram save aakum; "New chat" button press cheythaal clear aakum.'},
    {k: 'which best ai chatgpt gemini claude compare difference better', a:
      'Ellaam nallathaanu, use anusarichu:\n- **ChatGPT**: all-rounder, writing, ideas, images.\n- **Gemini**: Google apps (Gmail, Docs, YouTube) koode work cheyyum.\n- **Claude**: long documents, careful writing.\n- **Perplexity**: sources ulla answers (research).\n\nTudakkathil ChatGPT allenkil Gemini mathi. Ellaathilum free plan undu!'},
    {k: 'scam fraud fake message call link lottery kyc otp cheat', a:
      'Scam pedi aano? 🚨 Ee prompt use cheyyu:\n\n"I received this message: ____ (paste). Is it likely a scam? List the warning signs and tell me what I should do to stay safe."\n\nPinne orikkalum OTP, PIN aarkkum kodukkaruthu. Doubt undenkil **1930** (Cyber Crime helpline) vilikkuka, allenkil cybercrime.gov.in-il report cheyyuka.'},
    {k: 'who made creator owner contact collab collaboration sponsor email business inquiry', a:
      'AI Cowboy Malayalam oru Instagram channel aanu: AI tips for Malayali students, job seekers, small businesses. Collab or contact-nu Instagram DM cheyyu: **@aicowboy.malayalam** 🤠'},
    {k: 'app install home screen download phone mobile', a:
      'Ee website app pole install cheyyam 📱:\n- **Android (Chrome)**: menu ⋮ → **Add to Home screen**\n- **iPhone (Safari)**: Share button → **Add to Home Screen**\n\nCowboy icon home screen-il varum!'},
    {k: 'image generate picture create ai art drawing', a:
      'AI image undaakkan free options: **ChatGPT** (free plan-il limited images), **Microsoft Copilot** (free, image creation undu), **Canva** (AI image tools). Prompt tip: subject + style + lighting + background clearly ezhuthuka, e.g. "A cartoon cowboy in Kerala backwaters, sunset light, 3D style".'},
  ].map(f => ({...f, kw: new Set(keyWords(f.k))}));

  /* ---------------- brain ---------------- */
  const latestTip = () => (D.tips() || [])[0];
  const greetings = ['Namaskaram! 🤠', 'Hey partner! 🤠', 'Hai! 🤠'];
  const QUICK = ['Resume prompt venam', 'Free AI tools for students', "Today's tip", 'Is this website free?', 'Video edit cheyyan AI tool'];

  function toolCards(list) {
    return list.map(t => ({title: t.n, badge: t.f, sub: t.d, url: t.u}));
  }
  function libCards(list) {
    return list.map(x => ({title: x.t, badge: x.c, sub: x.d, copy: x.p}));
  }
  function extActions(q) {
    return [
      {label: 'Ask ChatGPT', kind: 'ext', to: 'chatgpt', q, main: true},
      {label: 'Ask Perplexity', kind: 'ext', to: 'perplexity', q},
      {label: 'Ask Gemini', kind: 'ext', to: 'gemini', q},
    ];
  }

  function slot(msg, taskRe) {
    let s = ' ' + msg.toLowerCase() + ' ';
    s = s.replace(taskRe, ' ');
    s = s.replace(/\b(make|create|write|generate|give|build|prepare|me|a|an|the|my|prompt|prompts|for|about|on|of|venam|vende|undakki|undakkan|undaakki|tharu|tharo|pls|please|plz|oru|ente|enikku|enik|i|need|want|can|you|help|with|cheythu|cheyyan|ezhuthi|ezhuthan|ai|chatgpt|good|best|nalla|job|post|as)\b/g, ' ');
    s = s.replace(/[^\p{L}\p{N}\s.,&'-]/gu, ' ').replace(/\s+/g, ' ').trim();
    return s.length > 1 && s.length < 80 ? s.replace(/^./, c => c.toUpperCase()) : '';
  }

  function makePrompt(msg, low) {
    let id = null;
    for (const [k, re] of Object.entries(TASK_SYN)) if (re.test(low)) { id = k; break; }
    const wantsPrompt = /\bprompts?\b/.test(low);
    if (!id && !wantsPrompt) return null;
    if (!id && /\b(what is|what are|whats|what's|enthaanu|enthanu|meaning|ennaal|ennal|define)\b/.test(low)) return null;
    if (!id) {
      return {text: 'Sure! 🤠 Enthinulla prompt aanu venda? Thaazhe onnu select cheyyu, allenkil type cheyyu (e.g. "resume prompt for accountant").',
        actions: D.TASKS.map(t => ({label: t.name, kind: 'say', q: `${t.name} prompt`}))};
    }
    const task = D.TASKS.find(t => t.id === id);
    let a = slot(msg, TASK_SYN[id]);
    let b = '';
    if (id === 'study') {
      const lv = low.match(/\b(class \d+|\d+(th|st|nd|rd) (std|standard|class)|plus (one|two)|\+[12]|degree|b\.?tech|btech|engineering|college|psc|upsc)\b/);
      if (lv) b = lv[0].replace(/^./, c => c.toUpperCase()) + '';
      a = slot(msg.replace(lv ? new RegExp(lv[0].replace(/[.+]/g, '\\$&'), 'i') : /$^/, ' ').replace(/\b(explain|study|studies|padikkan|padikkanam|help|lesson|chapter|topic)\b/gi, ' '), /$^/);
    }
    if (id === 'explain') {
      const m = low.replace(/\b(explain|simple aayi|in simple words|simple words|please|pls|can you|me)\b/g, ' ').replace(/\s+/g, ' ').trim().match(/^(.*?)(?:\s+(?:for|to)\s+(.+))?$/);
      a = (m[1] || '').trim().replace(/^./, c => c.toUpperCase());
      b = (m[2] || '').trim();
    }
    if (id === 'business') {
      const off = low.match(/\b((onam|christmas|xmas|vishu|eid|ramadan|diwali|new year|summer|monsoon|festival|special|weekend|launch)\s+)?(offer|sale|discount|combo|launch|opening)\b.*$/);
      if (off) { b = off[0].replace(/^./, c => c.toUpperCase()); a = slot(msg.toLowerCase().replace(off[0], ' '), TASK_SYN.business); }
    }
    if (id === 'interview') a = a.replace(/\b(practice|practise|mock|round|questions?)\b/gi, ' ').replace(/\s+/g, ' ').trim().replace(/^./, c => c.toUpperCase());
    if (id === 'email') {
      const to = low.match(/\bto (my |the |our )?([a-z]+)(?= for| about| regarding|$| [a-z]+ for)( [a-z]+(?= for| about))?/);
      const rest = (to ? low.replace(to[0], ' ') : low)
        .replace(/\b(write|make|create|draft|give|me|an?|the|my|e-?mail|mail|letter|application|prompt|venam|pls|please|for me)\b/g, ' ')
        .replace(/\s+/g, ' ').trim().replace(/^(for|about|regarding)\s+/, '');
      a = to ? (to[2] + (to[3] || '')).replace(/^./, c => c.toUpperCase()) : '';
      b = rest ? rest.replace(/^./, c => c.toUpperCase()) : '';
    }
    const NEUTRAL = {resume: 'I will share my details when you ask', interview: 'entry level', study: 'school (Kerala syllabus)',
      business: 'our latest products and offers', email: 'a request I will explain when you ask', explain: 'a complete beginner'};
    const A = a || (id === 'email' ? 'my manager' : task.a[1].replace('e.g. ', '')), B = b || NEUTRAL[id];
    let p = task.make(A, B);
    if (/malayalam/.test(low)) p += ' Reply in simple Malayalam (you can keep technical words in English).';
    p += '\n\nBefore you answer, ask me 3 questions so you understand my situation better.';
    const missing = a ? '' : `\n\nTip: "${task.a[0]}" ningalude details vechu maattu: Prompt maker-il open cheythaal easy aayi edit cheyyam.`;
    return {
      text: `Ithaa ninte **${task.name}** prompt 👇 Copy cheythu ChatGPT/Gemini-il paste cheyyu.${missing}`,
      code: p,
      actions: [
        {label: 'Copy prompt', kind: 'copy', value: p, main: true},
        {label: 'Open in Prompt maker', kind: 'task', id, a: a || '', b: b || ''},
        {label: 'Send to ChatGPT', kind: 'ext', to: 'chatgpt', q: p},
      ],
    };
  }

  function toolsAnswer(low, explicitOnly) {
    const ws = wordSet(low);
    const named = D.TOOLS.filter(t => low.includes(t.n.toLowerCase()) ||
      (t.n.split(' ').pop().length > 4 && ws.has(t.n.toLowerCase().split(' ').pop().replace(/\W/g, ''))));
    if (named.length && !/\b(tools?|apps?|list|which|ethu|suggest)\b/.test(low)) {
      const t = named[0];
      return {text: `**${t.n}** (${t.f}): ${t.d}`, cards: toolCards(named.slice(0, 3)),
        actions: [{label: `Open ${t.n}`, kind: 'url', url: t.u, main: true}, {label: 'All free tools', kind: 'tools', c: 'All'}]};
    }
    const w = new Set(words(low));
    let cat = null, best = 0;
    for (const [c, syn] of Object.entries(TOOL_SYN)) {
      const n = syn.filter(s => w.has(s)).length;
      if (n > best) { best = n; cat = c; }
    }
    const askTools = /\b(tools?|apps?|software|ai for|which ai|ethu ai|free ai|suggest|recommend)\b/.test(low);
    if (explicitOnly && !askTools && !named.length) return null;
    if (!cat && !askTools) return null;
    if (!cat && /\b(which|ethu|best|better|compare|difference)\b/.test(low)) return {text: FAQ.find(f => f.k.startsWith('which')).a,
      actions: [{label: 'See all free tools', kind: 'tools', c: 'All'}]};
    if (!cat && !named.length) {
      return {text: 'Ente list-il **12 free AI tools** undu 🧰. Enthinu vendiyaanu? Category select cheyyu:',
        actions: [...new Set(D.TOOLS.map(t => t.c))].map(c => ({label: c, kind: 'say', q: `Free AI tools for ${c}`}))
          .concat([{label: 'Show all tools', kind: 'tools', c: 'All'}])};
    }
    const list = D.TOOLS.filter(t => t.c === cat);
    const label = {Chat: 'chat & writing', Study: 'study', Language: 'translation', Design: 'design & photos', Video: 'video & Reels'}[cat];
    return {text: `**${label}** nu ulla free AI tools 👇`, cards: toolCards(list),
      actions: [{label: `See ${cat} tools on site`, kind: 'tools', c: cat}, {label: 'All tools', kind: 'tools', c: 'All'}]};
  }

  function libraryAnswer(low, mode) {
    const browse = /\b(library|all prompts|prompts list|list of prompts|prompt list|ready prompts?|copy.?ready)\b/.test(low) ||
      (/\bprompts\b/.test(low) && /\b(students?|study|jobs?|business|daily|life|show|list)\b/.test(low));
    const kw = keyWords(low).filter(w => !['prompt', 'prompts', 'library'].includes(w));
    const scored = D.LIB.map(x => {
      const title = wordSet(x.t), rest = wordSet(x.d + ' ' + x.c);
      const titleHits = kw.filter(w => hit(title, w)).length;
      return {x, titleHits, s: kw.reduce((n, w) => n + (hit(title, w) ? 2 : hit(rest, w) ? 1 : 0), 0)};
    }).filter(o => o.s > 0).sort((a, b) => b.s - a.s);
    let c = null;
    if (/\bstud(y|ent|ents)|exam|notes\b/.test(low)) c = 'Study';
    else if (/\bjobs?|career|resume|interview|cover\b/.test(low)) c = 'Jobs';
    else if (/\bbusiness|shop|customer|offer|instagram caption\b/.test(low)) c = 'Business';
    else if (/\bdaily|life|scam|translate|meal|budget\b/.test(low)) c = 'Daily life';
    if (mode === 'title') {
      const top = scored.filter(o => o.titleHits >= 2 && o.titleHits >= kw.length - 1);
      return top.length ? {text: 'Ente library-il ithinu oru ready prompt undu 👇 ____ bhaagam ningalude details vechu fill cheyyu.',
        cards: libCards(top.slice(0, 1).map(o => o.x)), actions: [{label: 'Open prompt library', kind: 'lib', q: top[0].x.t, c: 'All'}]} : null;
    }
    if (mode === 'browse' && browse) {
      const list = c ? D.LIB.filter(x => x.c === c) : D.LIB.slice(0, 4);
      return {text: c ? `**${c}** prompts 👇 Copy button press cheythaal mathi.` : `Library-il **${D.LIB.length} tested prompts** undu. Chila examples 👇`,
        cards: libCards(list), actions: [{label: 'Open prompt library', kind: 'lib', q: '', c: c || 'All'}]
          .concat(c ? [] : ['Study', 'Jobs', 'Business', 'Daily life'].map(k => ({label: `${k} prompts`, kind: 'say', q: `${k} prompts list`})))};
    }
    if (mode === 'search' && scored.length && scored[0].s >= 2) {
      const top = scored.filter(o => o.s >= Math.max(2, scored[0].s * 0.75)).slice(0, 2).map(o => o.x);
      return {text: 'Ente library-il ithu match aakunnu 👇 ____ bhaagam ningalude details vechu fill cheyyu.', cards: libCards(top),
        actions: [{label: 'Search in library', kind: 'lib', q: kw.slice(0, 2).join(' '), c: 'All'}]};
    }
    return null;
  }

  function tipAnswer(low) {
    if (!/\b(tips?|today|todays|innathe|innu|daily|latest|new video|last video|archive)\b/.test(low)) return null;
    if (/\bprompts?\b/.test(low) && !/\btips?\b/.test(low)) return null;
    const tips = D.tips() || [];
    if (!tips.length) return {text: 'Tips load aakunnu… oru second kazhinju veendum chodikku 🙂'};
    if (/\b(all|ella|list|archive|previous|old|pazhaya)\b/.test(low) && tips.length > 1) {
      return {text: `Ithu vare **${tips.length} tips** undu:\n` + tips.slice(0, 8).map(t => `- ${t.date}: ${t.title}`).join('\n'),
        actions: [{label: 'Open Daily tips', kind: 'go', id: 'tips', main: true}]};
    }
    const t = tips[0];
    return {
      text: `**Latest tip (${t.date}): ${t.title}**\n` + (t.steps || []).map((s, i) => `${i + 1}. **${s.h}:** ${s.text}`).join('\n'),
      actions: [{label: 'All tips', kind: 'go', id: 'tips'}, {label: 'Follow for daily tips', kind: 'url', url: D.instagram, main: true}],
    };
  }

  function faqAnswer(low, need = 1) {
    const kw = keyWords(low);
    if (!kw.length) return null;
    let best = null, bs = 0;
    for (const f of FAQ) {
      const s = kw.filter(w => f.kw.has(w)).length;
      if (s > bs) { bs = s; best = f; }
    }
    if (need >= 2) return bs >= 2 ? {text: best.a} : null;
    return bs >= 1 && (bs >= 2 || kw.length <= 3) ? {text: best.a} : null;
  }

  function localAnswer(msg) {
    const low = msg.toLowerCase().trim();
    const n = words(low).length;
    if (has(low, /^(hi+|hello+|hey+|hai+|helo|hlo|namaskaram|namaste|good (morning|afternoon|evening|night)|yo|sup)\b/) && n <= 4)
      return {text: `${pick(greetings)} Njan **AI Cowboy**, ee website-inte assistant. Prompt undaakkaan, free AI tools kandupidikkan, daily tips parayaan njan ready. Enthu venam?`, actions: QUICK.slice(0, 4).map(q => ({label: q, kind: 'say', q}))};
    if (has(low, /\b(thanks?|thank you|thx|tnx|nanni|nandi|super|adipoli|kollam|nice|great|awesome)\b/) && n <= 6)
      return {text: pick(['Santhosham! 🤠 Vere enthenkilum venel chodikku.', 'Adipoli! 😄 Daily tips-nu Instagram-il follow cheyyan marakkalle.', 'Welcome partner! 🤠'])};
    if (has(low, /\b(bye|tata|see you|pinne kaanaam|pinne kanam|good night)\b/) && n <= 5)
      return {text: 'Bye partner! 🤠 Naale puthiya tip-um aayi kaanaam.', actions: [{label: 'Follow on Instagram', kind: 'url', url: D.instagram, main: true}]};
    if (has(low, /\b(who are you|what are you|ningal aara|nee aara|aaraanu|what can you do|enthokke cheyyam|your name)\b|^(help|help me|sahayam)\W*$/) && n <= 8)
      return {text: 'Njan **AI Cowboy** 🤠, ee site-inte AI assistant. Njan cheyyunnathu:\n- Ninte aavashyathinu **perfect prompt** undaakki tharum\n- **Free AI tools** suggest cheyyum (study, design, video…)\n- **Daily tips** parayum\n- Site-il illatha chodyangal **ChatGPT/Gemini** ilekku ayachu tharum\n\nMalayalam, Manglish, English: ethilum chodikkam!', actions: QUICK.map(q => ({label: q, kind: 'say', q}))};
    if (has(low, /\b(insta|instagram|follow|channel|reels? kaan|your videos|dm)\b/))
      return {text: 'Daily AI tips Reels Instagram-il undu 🎬: **@aicowboy.malayalam**. Follow cheythaal oru tip-um miss aakilla!', actions: [{label: 'Open Instagram', kind: 'url', url: D.instagram, main: true}]};
    const named = D.TOOLS.filter(t => low.includes(t.n.toLowerCase()) || low.includes(t.n.toLowerCase().split(' ').pop()) && t.n.split(' ').pop().length > 4);
    if (named.length >= 2 && has(low, /\b(vs|versus|or|compare|comparison|difference|better|best)\b/))
      return {text: FAQ.find(f => f.k.startsWith('which')).a, cards: toolCards(named.slice(0, 4))};
    if (!named.length && has(low, /\b(free aano|is it free|is this (site|website) free|cost|price|paisa|charge|subscription)\b/)) return faqAnswer('free cost price');
    if (has(low, /\b(install|home screen|homescreen|download|app aayi)\b/) && !has(low, /\btools?\b/)) return faqAnswer('app install home screen');
    return tipAnswer(low) || toolsAnswer(low, true) || libraryAnswer(low, 'browse') || libraryAnswer(low, 'title') ||
      faqAnswer(low, 2) || makePrompt(msg, low) || libraryAnswer(low, 'search') || toolsAnswer(low, false) || faqAnswer(low, 1);
  }

  /* ---------------- site context for the real-AI worker ---------------- */
  function siteContext() {
    const t = latestTip();
    return [
      'Site: AI Cowboy Malayalam: free AI help in Malayalam/Manglish. Sections: Prompt maker (#maker), Prompt library (#prompts), Free AI tools (#tools), Daily tips (#tips). Instagram: @aicowboy.malayalam.',
      'Prompt maker tasks: ' + D.TASKS.map(x => x.name).join(', ') + '.',
      'Prompt library: ' + D.LIB.map(x => `${x.t} [${x.c}]: ${x.p}`).join(' | '),
      'Free tools: ' + D.TOOLS.map(x => `${x.n} (${x.c}, ${x.f}): ${x.d} ${x.u}`).join(' | '),
      t ? `Latest tip ${t.date}: ${t.title}: ` + (t.steps || []).map(s => `${s.h}: ${s.text}`).join(' / ') : '',
    ].join('\n').slice(0, 7000);
  }

  async function askWorker(history) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 25000);
    try {
      const r = await fetch(API, {
        method: 'POST', headers: {'Content-Type': 'application/json'}, signal: ctrl.signal,
        body: JSON.stringify({messages: history.slice(-10), context: siteContext()}),
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok || !j.reply) throw new Error(j.error || 'HTTP ' + r.status);
      return String(j.reply);
    } finally { clearTimeout(timer); }
  }

  /* ---------------- UI ---------------- */
  const ICON = {
    expand: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>',
    shrink: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/></svg>',
    reset: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>',
    close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    send: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M3.4 20.4l17.45-7.48a1 1 0 0 0 0-1.84L3.4 3.6a.99.99 0 0 0-1.39.91L2 9.12c0 .5.37.93.87.99L17 12 2.87 13.88c-.5.07-.87.5-.87 1l.01 4.61c0 .71.73 1.2 1.39.91z"/></svg>',
  };
  const root = document.createElement('div');
  root.id = 'cb';
  root.innerHTML = `
    <div class="cb-scrim" data-act="shrink"></div>
    <button class="cb-fab" type="button" aria-label="Chat with AI Cowboy" aria-expanded="false" aria-controls="cbPanel">
      <img src="${AVATAR}" alt=""><span class="cb-hint">Doubt undo? Chodikku! 🤠</span>
    </button>
    <section class="cb-panel" id="cbPanel" role="dialog" aria-label="AI Cowboy chat">
      <header class="cb-head">
        <img class="cb-ava" src="${AVATAR}" alt="">
        <div class="cb-title"><b>AI Cowboy</b><small><i class="cb-dot"></i>Online · ${API ? 'AI assistant' : 'Site assistant'}</small></div>
        <button class="cb-ic cb-expand" type="button" data-act="expand" aria-label="Bigger chat window" title="Bigger window">${ICON.expand}</button>
        <button class="cb-ic" type="button" data-act="reset" aria-label="New chat" title="New chat">${ICON.reset}</button>
        <button class="cb-ic" type="button" data-act="close" aria-label="Close chat" title="Close">${ICON.close}</button>
      </header>
      <div class="cb-log" role="log" aria-live="polite"></div>
      <div class="cb-quick"></div>
      <form class="cb-form">
        <textarea rows="1" maxlength="1200" enterkeyhint="send" placeholder="Chodikku… e.g. resume prompt venam" aria-label="Type your message"></textarea>
        <button class="cb-send" type="submit" aria-label="Send">${ICON.send}</button>
      </form>
      <p class="cb-note">AI can make mistakes. Never share passwords or OTPs.</p>
    </section>`;
  document.body.appendChild(root);
  const $ = s => root.querySelector(s);
  const log = $('.cb-log'), input = $('textarea'), form = $('.cb-form'), fab = $('.cb-fab'), quick = $('.cb-quick');

  let history = [];         // {role:'user'|'bot', text, code?, cards?, actions?}
  try { history = JSON.parse(localStorage.getItem(STORE) || '[]'); } catch (e) { history = []; }
  const save = () => { try { localStorage.setItem(STORE, JSON.stringify(history.slice(-40))); } catch (e) {} };
  let busy = false;

  function bubble(m, animate) {
    const row = document.createElement('div');
    row.className = 'cb-msg ' + (m.role === 'user' ? 'user' : 'bot');
    if (!animate) row.style.animation = 'none';
    if (m.role === 'user') {
      row.innerHTML = `<div class="cb-bub">${esc(m.text).replace(/\n/g, '<br>')}</div>`;
    } else {
      const cards = (m.cards || []).map((c, i) => {
        const inner = `<b>${esc(c.title)}</b>${c.badge ? `<em>${esc(c.badge)}</em>` : ''}${c.sub ? `<span>${esc(c.sub)}</span>` : ''}`;
        const delay = animate ? ` style="animation-delay:${0.1 + i * 0.07}s"` : ' style="animation:none"';
        return c.url ? `<a class="cb-card" href="${esc(c.url)}" target="_blank" rel="noopener"${delay}>${inner}</a>`
          : `<div class="cb-card"${delay}>${inner}${c.copy ? `<div class="cb-acts" style="margin-top:8px;animation:none"><button type="button" class="cb-act main" data-copy="${esc(c.copy)}">Copy prompt</button></div>` : ''}</div>`;
      }).join('');
      const acts = (m.actions || []).map((a, i) =>
        `<button type="button" class="cb-act${a.main ? ' main' : ''}" data-a="${i}">${esc(a.label)}</button>`).join('');
      row.innerHTML = `<img class="cb-mini" src="${AVATAR}" alt=""><div class="cb-body">
        <div class="cb-bub">${md(m.text)}</div>
        ${m.code ? `<div class="cb-code">${esc(m.code)}</div>` : ''}
        ${cards ? `<div class="cb-cards">${cards}</div>` : ''}
        ${acts ? `<div class="cb-acts">${acts}</div>` : ''}</div>`;
      row._msg = m;
    }
    log.appendChild(row);
    log.scrollTop = log.scrollHeight;
    return row;
  }

  function renderAll() {
    log.innerHTML = '';
    if (!history.length) {
      history.push({role: 'bot', text: `${pick(greetings)} Njan **AI Cowboy**. Ee website-ile ellaa kaaryangalum enikku ariyaam: prompts, free AI tools, daily tips.\n\nEnthu venamenkilum chodikku, Malayalam-ilo Manglish-ilo English-ilo! 👇`});
      save();
    }
    history.forEach(m => bubble(m, false));
    quick.innerHTML = QUICK.map(q => `<button type="button" class="cb-act" data-q="${esc(q)}">${esc(q)}</button>`).join('');
  }

  async function botSay(m) {
    const t = document.createElement('div');
    t.className = 'cb-msg bot cb-typing';
    t.innerHTML = `<img class="cb-mini" src="${AVATAR}" alt=""><div class="cb-bub"><i></i><i></i><i></i></div>`;
    log.appendChild(t);
    log.scrollTop = log.scrollHeight;
    if (!reduced) await sleep(m._wait ?? Math.min(1100, 450 + (m.text || '').length * 3));
    t.remove();
    delete m._wait;
    history.push(m); save();
    bubble(m, true);
  }

  async function send(text) {
    text = String(text || '').trim();
    if (!text || busy) return;
    busy = true; $('.cb-send').disabled = true;
    history.push({role: 'user', text}); save();
    bubble({role: 'user', text}, true);
    input.value = ''; grow();
    try {
      const local = localAnswer(text);
      if (local) { await botSay(local); return; }
      if (API) {
        const t = document.createElement('div');
        t.className = 'cb-msg bot cb-typing';
        t.innerHTML = `<img class="cb-mini" src="${AVATAR}" alt=""><div class="cb-bub"><i></i><i></i><i></i></div>`;
        log.appendChild(t); log.scrollTop = log.scrollHeight;
        try {
          const msgs = history.filter(m => m.text).map(m => ({role: m.role === 'user' ? 'user' : 'assistant', content: (m.text + (m.code ? '\n' + m.code : '')).slice(0, 1500)}));
          const reply = await askWorker(msgs);
          t.remove();
          await botSay({text: reply, _wait: 0});
          return;
        } catch (e) {
          t.remove();
          await botSay({text: 'Sorry, ente AI connection ippo busy aanu 😅. Ninte chodyam ivide chodikkaam, one tap:', actions: extActions(text), _wait: 0});
          return;
        }
      }
      await botSay({text: pick(['Hmm, athu ee website-inte purathulla chodyam aanu 🤠.', 'Nalla chodyam! Pakshe athinte answer ente site-il illa 🤠.']) +
        ' Ninte chodyam njan **real AI**-ilekku ayachu tharaam, one tap mathi 👇\n\nAllenkil prompts, free tools, tips ivayekkurichu chodikku!', actions: extActions(text)});
    } finally {
      busy = false; $('.cb-send').disabled = false;
      if (!phone()) input.focus();
    }
  }

  function doAction(a) {
    switch (a.kind) {
      case 'say': return send(a.q);
      case 'copy': return D.copy(a.value);
      case 'url': return window.open(a.url, '_blank', 'noopener');
      case 'go': close(); return D.goTo(a.id);
      case 'task': close(); return D.openTask(a.id, a.a, a.b);
      case 'lib': close(); return D.searchLib(a.q, a.c);
      case 'tools': close(); return D.showTools(a.c);
      case 'ext': {
        const q = encodeURIComponent(a.q);
        if (a.to === 'chatgpt') return window.open('https://chatgpt.com/?q=' + q, '_blank', 'noopener');
        if (a.to === 'perplexity') return window.open('https://www.perplexity.ai/search?q=' + q, '_blank', 'noopener');
        D.copy(a.q);   // Gemini has no pre-fill link: copy the question, then open it
        return window.open('https://gemini.google.com/app', '_blank', 'noopener');
      }
    }
  }
  function flash(btn, txt) {
    const old = btn.textContent; btn.textContent = txt; btn.disabled = true;
    setTimeout(() => { btn.textContent = old; btn.disabled = false; }, 1400);
  }

  root.addEventListener('click', e => {
    const b = e.target.closest('button, .cb-scrim');
    if (!b || !root.contains(b)) return;
    if (b.dataset.copy) { D.copy(b.dataset.copy); return flash(b, 'Copied! ✓'); }
    if (b.dataset.q) return send(b.dataset.q);
    if (b.dataset.a !== undefined) {
      const m = b.closest('.cb-msg')._msg, a = m && m.actions[+b.dataset.a];
      if (!a) return;
      doAction(a);
      if (a.kind === 'copy') flash(b, 'Copied! ✓');
      if (a.kind === 'ext' && a.to === 'gemini') flash(b, 'Copied, paste in Gemini');
      return;
    }
    const act = b.dataset.act;
    if (b === fab) return open();
    if (act === 'close') return close();
    if (act === 'expand') return setBig(!root.classList.contains('big'));
    if (act === 'shrink') return setBig(false);
    if (act === 'reset') { history = []; save(); renderAll(); }
  });

  function setBig(on) {
    root.classList.toggle('big', on);
    const b = $('[data-act="expand"]');
    b.innerHTML = on ? ICON.shrink : ICON.expand;
    b.setAttribute('aria-label', on ? 'Smaller chat window' : 'Bigger chat window');
  }
  function open() {
    if (!log.children.length) renderAll();
    root.classList.add('open');
    fab.setAttribute('aria-expanded', 'true');
    $('.cb-hint').classList.remove('show');
    if (phone()) document.documentElement.classList.add('cb-lock');
    setTimeout(() => { log.scrollTop = log.scrollHeight; if (!phone()) input.focus(); }, 60);
    try { sessionStorage.setItem('aicb-seen', '1'); } catch (e) {}
  }
  function close() {
    root.classList.remove('open');
    setBig(false);
    fab.setAttribute('aria-expanded', 'false');
    document.documentElement.classList.remove('cb-lock');
  }

  function grow() { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 120) + 'px'; }
  input.addEventListener('input', grow);
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(input.value); }
  });
  form.addEventListener('submit', e => { e.preventDefault(); send(input.value); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && root.classList.contains('open')) close(); });
  addEventListener('resize', () => { if (!phone()) document.documentElement.classList.remove('cb-lock'); });

  // friendly hint bubble once per visit
  let seen = false;
  try { seen = sessionStorage.getItem('aicb-seen') === '1'; } catch (e) {}
  if (!seen) setTimeout(() => {
    if (root.classList.contains('open')) return;
    const h = $('.cb-hint'); h.classList.add('show');
    setTimeout(() => h.classList.remove('show'), 6000);
  }, 3500);

  // other parts of the site can open the chat: <a href="#chat">
  addEventListener('hashchange', () => { if (location.hash === '#chat') { open(); window.history.replaceState(null, '', location.pathname + location.search); } });
  if (location.hash === '#chat') open();

  window.AICB.chat = {open, close, send, localAnswer};
})();
