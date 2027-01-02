/* Resume Checker Mobile Analyzer — 100% offline, mirrors core/*.py */
(function (global) {
  "use strict";

  const DATA = global.SKILLS_DATA || { techSkills: [], softSkills: [], actionVerbs: [] };
  const TECH_SKILLS = DATA.techSkills || [];
  const SOFT_SKILLS = DATA.softSkills || [];
  const STRONG_VERBS = new Set(DATA.actionVerbs || []);

  const SECTION_PATTERNS = {
    Summary: /^(professional\s+summary|executive\s+summary|career\s+summary|summary|career\s+objective|objective|profile|about\s+me|professional\s+profile)$/,
    Education: /^(education|academic\s+background|academics|qualifications?|educational\s+qualifications?)$/,
    Experience: /^(work\s+experience|professional\s+experience|internship\s+experience|relevant\s+experience|industry\s+experience|practical\s+experience|related\s+experience|research\s+experience|experience|employment(\s+history)?|internships?|work\s+history|career\s+history)$/,
    Skills: /^(technical\s+skills|skills(\s*(&|and)\s*tools)?|core\s+competencies|competencies|technologies|tech\s+stack|areas\s+of\s+expertise|key\s+skills)$/,
    Projects: /^(academic\s+projects|personal\s+projects|technical\s+projects|software\s+projects|major\s+projects|mini\s+projects|key\s+projects|selected\s+projects|projects|portfolio)$/,
    Certifications: /^(certifications?|licenses?\s*(&|and)\s*certifications?|credentials?|courses?\s*(&|and)\s*certifications?|certifications?\s*(&|and)\s*(achievements?|awards?)|trainings?|online\s+courses?)$/,
    Achievements: /^(achievements?|accomplishments?|honors?\s*(&|and)\s*awards?|awards?|recognitions?|scholarships?|certifications?\s*(&|and)\s*(achievements?|awards?))$/,
    Publications: /^(publications?|research\s+papers?|research|papers?|journals?|conferences?)$/,
    Languages: /^(languages?|linguistic\s+skills?)$/,
    Volunteer: /^(volunteer(ing)?|community\s+service|extra[\s-]?curricular(\s+activities)?|leadership(\s*(&|and)\s*activities)?|activities|positions?\s+of\s+responsibility)$/,
    Interests: /^(interests?|hobbies)$/,
    References: /^(references?|referees?)$/,
  };

  const WEAK_PHRASES = {
    "responsible for": "Led / Owned / Managed",
    "duties included": "Delivered / Executed / Handled",
    "worked on": "Built / Engineered / Developed",
    "helped with": "Collaborated on / Accelerated / Supported",
    "assisted in": "Contributed to / Streamlined / Executed",
    "involved in": "Designed / Implemented / Coordinated",
    "participated in": "Contributed to / Presented at / Co-led",
    "tasked with": "Spearheaded / Completed / Delivered",
    "was in charge of": "Directed / Oversaw / Managed",
    "worked closely with": "Partnered with / Collaborated with",
    "tried to": "Delivered / Achieved",
    "got ": "Earned / Secured / Achieved",
    "did ": "Executed / Conducted / Completed",
    "made ": "Created / Built / Designed",
  };

  const WEAK_BULLET_START = /^(responsible for|duties included|worked on|worked with|helped(?: with| to)?|assisted(?: in| with)?|involved in|participated in|tasked with|was in charge of|made|did|got|used|learned|familiar with|knowledge of)\b/i;

  const CLICHES = [
    "team player", "detail-oriented", "detail oriented", "self-starter",
    "go-getter", "results-driven", "results driven", "hard worker",
    "hardworking", "dynamic", "synergy", "guru", "rockstar", "ninja",
    "wizard", "thought leader", "passionate about", "fast learner",
    "quick learner", "outside the box", "wear many hats", "people person",
    "perfectionist", "highly motivated",
  ];

  const BAD_EMAIL_WORDS = [
    "cool", "boy", "girl", "cutie", "baby", "sweet", "sexy", "hot",
    "gamer", "pro", "king", "queen", "boss", "hacker", "noob", "swag",
    "devil", "angel", "ninja", "crazy", "funny", "lol", "xxx", "69", "420",
  ];

  const COMMON_TYPOS = {
    teh: "the", recieve: "receive", recieved: "received", managment: "management",
    mangement: "management", experiance: "experience", expereince: "experience",
    proffesional: "professional", profesional: "professional", responsable: "responsible",
    responsibilites: "responsibilities", deveoper: "developer", developement: "development",
    succesful: "successful", successfull: "successful", acheived: "achieved",
    achievment: "achievement", colloboration: "collaboration", colaboration: "collaboration",
    langauge: "language", programing: "programming", certifcation: "certification",
    certificaton: "certification", eduction: "education", intership: "internship",
    internhsip: "internship", communcation: "communication", communiction: "communication",
    organzation: "organization", seperate: "separate", definately: "definitely",
    occured: "occurred", enviroment: "environment", knowlege: "knowledge",
    bussiness: "business", impliment: "implement", implimented: "implemented",
    architech: "architect", databse: "database", algorithmn: "algorithm",
    framewrok: "framework", javasript: "javascript", javascritp: "javascript",
    pyhton: "python", mircosoft: "microsoft", microsft: "microsoft",
    excell: "excel", powerpont: "powerpoint", oppurtunity: "opportunity",
    oportunity: "opportunity", referance: "reference", adress: "address",
    calender: "calendar", independant: "independent", maintainance: "maintenance",
    neccessary: "necessary", performace: "performance", perfomance: "performance",
    recomend: "recommend", strenght: "strength", succesfully: "successfully",
    tecnical: "technical", techincal: "technical", universiy: "university",
    univeristy: "university", bachlor: "bachelor", bacheler: "bachelor",
    enginering: "engineering", enginnering: "engineering", sciene: "science",
    analyis: "analysis", optimizaton: "optimization", automaton: "automation",
    intergration: "integration", documnetation: "documentation", gihub: "github",
    linkdin: "linkedin", sumary: "summary", objectve: "objective",
    projcet: "project", skils: "skills",
  };

  const STOPWORDS = new Set([
    "a","an","the","and","or","but","if","then","else","for","of","to","in","on","at",
    "by","with","from","as","is","are","was","were","be","been","being","have","has",
    "had","do","does","did","will","would","shall","should","can","could","may","might",
    "must","we","you","your","our","they","their","this","that","these","those","who",
    "what","when","where","why","how","all","any","both","each","few","more","most",
    "other","some","such","no","not","only","own","same","so","than","too","very",
    "just","about","into","over","after","before","between","under","again","further",
    "once","here","there","work","working","role","position","team","company",
    "candidate","experience","years","year","strong","good","great","plus","preferred",
    "required","requirements","responsibilities","ability","skills","skill","knowledge",
    "understanding","familiarity","etc","job","description","looking","seeking","join",
    "help","build","using","across","within","including","related","field","degree",
    "minimum","bonus","opportunity","day","days","week","month","well","also","like",
    "make","new","hands","proven","excellent","passionate","environment","fast","paced",
  ]);

  const CONTEXT_VERBS = [
    [["api","backend","server","database","sql","pipeline","script"], "Engineered / Architected / Automated"],
    [["app","website","ui","frontend","react","dashboard","design","android"], "Built / Designed / Launched"],
    [["model","ml","ai","accuracy","dataset","nlp","prediction"], "Trained / Developed / Optimized"],
    [["bug","error","issue","crash","fix","latency","slow"], "Resolved / Reduced / Debugged"],
    [["team","member","student","club","event","hackathon"], "Led / Coordinated / Mentored"],
    [["report","analysis","chart","excel","sales","metric"], "Analyzed / Visualized / Presented"],
    [["test","qa","quality","unit"], "Validated / Tested / Automated"],
  ];

  const METRIC_RE = /(?:[$₹€£]\s*\d[\d,.]*\s*(?:k|m|b|lakh|lakhs|cr|crore|million|billion)?\b|\b\d+(?:\.\d+)?\s*(?:%|percent|x\b|×|times)|\b\d+(?:\.\d+)?\s*(?:ms|sec|secs|seconds?|mins?|minutes?|hrs?|hours?|days?|weeks?|months?|years?|gb|tb|mb|kb|fps)\b|\b\d+\.\d+\s*s\b|\b\d[\d,]*\+?\s*(?:users?|clients?|customers?|students?|members?|people|engineers?|developers?|employees?|analysts?|visitors?|subscribers?|followers?|learners?|projects?|apps?|requests?|queries?|records?|tickets?|transactions?|orders?|downloads?|stars?|commits?|bugs?|issues?|endpoints?|deployments?|builds?|pages?)\b|\b(?:top|rank(?:ed)?|placed)\s*#?\s*\d+|\b(?:increased|decreased|reduced|improved|boosted|grew|saved|cut|raised|served|processed|handled)\b[^.\n]{0,30}\d+)/gi;

  const DATE_RE = /\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?[\s,\-/']*\d{2,4}\b|\b(?:19|20)\d{2}\s*[-–—to]+\s*(?:(?:19|20)\d{2}|present|current|ongoing|now)\b|\b(?:0?[1-9]|1[0-2])\/(?:19|20)\d{2}\b/gi;

  const EMAIL_RE = /[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}/;
  const PHONE_RE = /(?<!\d)(\+?\d{1,3}[\s\-.]?)?(\(?\d{3,5}\)?[\s\-.]?)\d{3,5}(?:[\s\-.]?\d{3,5})?(?!\d)/g;
  const LINKEDIN_RE = /(https?:\/\/)?(www\.)?linkedin\.com\/(in|pub)\/[a-zA-Z0-9_\-]+\/?/i;
  const GITHUB_RE = /(https?:\/\/)?(www\.)?github\.com\/[a-zA-Z0-9_\-]+\/?/i;
  const URL_RE = /(https?:\/\/[^\s,)>]+|www\.[^\s,)>]+)/gi;
  const GPA_RE = /\b(?:cgpa|gpa|sgpa)\s*[:=\-]?\s*(\d(?:\.\d{1,2})?(?:\s*\/\s*(?:4(?:\.0)?|5(?:\.0)?|10(?:\.0)?))?)/i;
  const BULLET_RE = /^\s*(?:[•▪▸◦‣●○◆◇►\-–—*]|\d+[.)])\s+(.+)/;
  const FIRST_PERSON_RE = /\b(i|i'm|i've|my|me|myself|we|our|ours)\b/gi;

  function escapeRegex(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function extractSkills(text, list) {
    const lower = text.toLowerCase();
    const out = new Set();
    for (const skill of list) {
      if (skill === "c") {
        if (/(?:(?<=[,/|•(\s])C(?=[,/|•)\s])(?=\s*(?:[,/|•)]|programming|language|and\b|c\+\+))|\bc\s+(?:programming|language)\b|\bc\/c\+\+|\bc\s*,\s*c\+\+)/.test(text)) {
          out.add(skill);
        }
      } else if (skill === "go") {
        if (/\b(?:golang|Go\s+(?:programming|language|developer|engineer|backend))\b|(?<=[,/|•(\s])Go(?=[,/|•)\n])/.test(text)) {
          out.add(skill);
        }
      } else {
        const re = new RegExp("(?<![a-zA-Z0-9])" + escapeRegex(skill) + "(?![a-zA-Z0-9])");
        if (re.test(lower)) out.add(skill);
      }
    }
    return Array.from(out).sort();
  }

  function countSkillOccurrences(text, skills) {
    const lower = text.toLowerCase();
    const counts = {};
    for (const s of skills) {
      if (s.length <= 2) continue;
      const re = new RegExp("(?<![a-zA-Z0-9])" + escapeRegex(s) + "(?![a-zA-Z0-9])", "g");
      const m = lower.match(re);
      if (m && m.length) counts[s] = m.length;
    }
    return counts;
  }

  function guessName(lines, email) {
    const skip = new Set(["resume","curriculum","vitae","cv","summary","profile","objective","education","experience","skills","contact","email","phone","mobile","address","linkedin","github","page"]);
    for (const ln of lines.slice(0, 5)) {
      if (ln.includes("@") || /https?|www\./i.test(ln)) continue;
      if ((ln.match(/\d/g) || []).length >= 3) continue;
      const words = ln.match(/[A-Za-z][A-Za-z'.\-]*/g) || [];
      if (words.length >= 1 && words.length <= 4 && ln.length <= 42) {
        if (words.some(w => skip.has(w.toLowerCase()))) continue;
        return words.join(" ");
      }
    }
    if (email) {
      const local = email.split("@")[0].replace(/\d+/g, "");
      const parts = local.split(/[._\-]+/).filter(p => p.length >= 2).map(p => p[0].toUpperCase() + p.slice(1));
      if (parts.length) return parts.slice(0, 3).join(" ");
    }
    return "";
  }

  function detectSections(lines) {
    const detected = {};
    for (const k of Object.keys(SECTION_PATTERNS)) detected[k] = false;
    for (const ln of lines) {
      let c = ln.replace(/^[\s\d.\-–—:•*|[\]#]+/, "").replace(/[\s:\-–—_|]+$/, "").trim();
      if (!c || c.length > 52 || c.split(/\s+/).length > 6) continue;
      const low = c.toLowerCase();
      for (const [sec, re] of Object.entries(SECTION_PATTERNS)) {
        if (re.test(low)) detected[sec] = true;
      }
    }
    const fullLow = lines.join("\n").toLowerCase();
    if (!detected.Education && /\b(b\.?tech|m\.?tech|bachelor of|master of|b\.?sc|m\.?sc|bca|mca|bba|mba)\b/.test(fullLow)) {
      detected.Education = true;
    }
    return detected;
  }

  function extractPhone(text) {
    PHONE_RE.lastIndex = 0;
    let m;
    while ((m = PHONE_RE.exec(text)) !== null) {
      const digits = m[0].replace(/\D/g, "");
      if (digits.length >= 10 && digits.length <= 13) return m[0].trim();
    }
    return "";
  }

  function extractInfo(text, mode) {
    const lower = text.toLowerCase();
    const lines = text.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    const email = (text.match(EMAIL_RE) || [""])[0];
    const phone = extractPhone(text);
    const linkedinMatch = text.match(LINKEDIN_RE);
    const githubMatch = text.match(GITHUB_RE);
    const urls = (text.match(URL_RE) || []).slice(0, 10);
    const hasPortfolio = urls.some(u => !/linkedin\.com|github\.com|mailto:/i.test(u));

    const sections = detectSections(lines);
    const skills = extractSkills(text, TECH_SKILLS);
    const softSkills = extractSkills(text, SOFT_SKILLS);
    const skillCounts = countSkillOccurrences(text, skills);

    const bullets = [];
    for (const raw of text.split(/\r?\n/)) {
      const m = raw.match(BULLET_RE);
      if (m && m[1].trim().split(/\s+/).length >= 4) bullets.push(m[1].trim());
    }

    const metrics = text.match(METRIC_RE) || [];
    const dates = text.match(DATE_RE) || [];
    const gpaMatch = text.match(GPA_RE);
    const gpa = gpaMatch ? gpaMatch[1] : "";

    let expYears = 0;
    const expRe = /(\d+)\+?\s*years?\s+(?:of\s+)?(?:[\w\s]{0,20})?(?:experience|exp\b)/gi;
    let em;
    while ((em = expRe.exec(text)) !== null) {
      const v = parseInt(em[1], 10);
      if (v < 50 && v > expYears) expYears = v;
    }

    let isStudent = true;
    if (mode === "student") isStudent = true;
    else if (mode === "experienced") isStudent = false;
    else {
      if (expYears >= 2) isStudent = false;
      else {
        let sig = gpa ? 1 : 0;
        if (/\b(fresher|student|undergraduate|graduating|expected\s+\d{4}|class\s+of\s+\d{4}|semester|b\.?tech|bca|b\.?e\.?|pursuing)\b/.test(lower)) sig++;
        if (/\b(intern|internship|academic\s+project|college|university)\b/.test(lower)) sig++;
        isStudent = sig >= 2 || expYears === 0;
      }
    }

    const strongVerbCounts = {};
    for (const verb of STRONG_VERBS) {
      const re = new RegExp("\\b" + escapeRegex(verb) + "\\b", "g");
      const m = lower.match(re);
      if (m && m.length) strongVerbCounts[verb] = m.length;
    }

    const words = Array.from(new Set(text.match(/\b[a-zA-Z]{3,}\b/g) || []));
    const typos = [];
    const seenTypos = new Set();
    for (const w of words) {
      const wl = w.toLowerCase();
      if (COMMON_TYPOS[wl] && !seenTypos.has(wl)) {
        seenTypos.add(wl);
        typos.push([w, COMMON_TYPOS[wl]]);
      }
    }
    typos.sort((a, b) => a[0].toLowerCase().localeCompare(b[0].toLowerCase()));

    const fpScope = bullets.length ? bullets.join("\n") : text;
    const fpMatches = fpScope.match(FIRST_PERSON_RE) || [];
    const fpFreq = {};
    for (const w of fpMatches) fpFreq[w.toLowerCase()] = (fpFreq[w.toLowerCase()] || 0) + 1;
    const fpExamples = Object.entries(fpFreq).sort((a, b) => b[1] - a[1]).slice(0, 3).map(x => x[0]);

    const dateStyles = [];
    if (/\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}\b/i.test(text)) dateStyles.push("Month YYYY");
    if (/\b(?:0?[1-9]|1[0-2])\/\d{4}\b/.test(text)) dateStyles.push("MM/YYYY");

    const wordCount = (text.trim().match(/\S+/g) || []).length;
    const hasInternship = /\bintern(ship)?\b/.test(lower);

    const info = {
      name: guessName(lines, email),
      email, phone,
      linkedinUrl: linkedinMatch ? linkedinMatch[0] : "",
      githubUrl: githubMatch ? githubMatch[0] : "",
      hasLinkedin: Boolean(linkedinMatch) || lower.includes("linkedin.com"),
      hasGithub: Boolean(githubMatch) || lower.includes("github.com"),
      hasPortfolio,
      skills, softSkills, skillCounts, sections,
      wordCount, bullets, bulletCount: bullets.length,
      strongVerbsFound: Object.keys(strongVerbCounts).sort(),
      strongVerbCounts,
      hasMetrics: metrics.length > 0,
      metricCount: metrics.length,
      hasDates: dates.length > 0,
      dateStyles, gpa, hasInternship, expYears, isStudent,
      typos: typos.slice(0, 12),
      firstPersonCount: fpMatches.length,
      firstPersonExamples: fpExamples,
      completenessScore: 0,
    };

    // Completeness (student-aware)
    let score = 0;
    if (info.email) score += 10;
    if (info.phone) score += 5;
    if (info.hasLinkedin || info.hasGithub || info.hasPortfolio) score += 5;
    if (sections.Education) score += 15;
    if (sections.Skills) score += 12;
    if (isStudent) {
      if (sections.Projects) score += 10;
      if (sections.Experience || hasInternship) score += 8;
      else if (sections.Volunteer || sections.Achievements) score += 4;
      if (sections.Summary) score += 5;
    } else {
      if (sections.Experience) score += 15;
      if (sections.Summary) score += 5;
      if (sections.Projects) score += 3;
    }
    if (sections.Certifications) score += 5;
    if (sections.Achievements) score += 4;
    if (sections.Publications || sections.Volunteer) score += 3;
    if (info.metricCount >= 3) score += 10;
    else if (info.hasMetrics) score += 5;
    if (wordCount >= 280) score += 5;
    if (skills.length >= 6) score += 3;
    info.completenessScore = Math.min(100, score);

    return info;
  }

  function isTechResume(info, lower) {
    const cues = ["software","developer","engineer","programming","computer science","backend","frontend","fullstack","full-stack","data science","machine learning","web development","devops","cybersecurity","cloud","ai/ml","b.tech","btech","bca","mca"];
    if (cues.some(c => lower.includes(c))) return true;
    const devSkills = new Set(["python","java","javascript","typescript","c++","c#","react","node.js","nodejs","django","flask","fastapi","docker","aws","tensorflow","pytorch","git","github","sql"]);
    return info.skills.filter(s => devSkills.has(s)).length >= 2;
  }

  function checkQuality(text, info, meta) {
    const issues = [];
    const add = (severity, category, message, fix, evidence) => issues.push({ severity, category, message, fix: fix || "", evidence: evidence || "" });
    const lower = text.toLowerCase();
    const isTech = isTechResume(info, lower);

    if (meta) {
      const ftype = (meta.fileType || "").toLowerCase();
      if (meta.usedOcr) {
        add("error", "ATS Compatibility", "Resume was parsed using OCR (image or scanned file).", "Export a selectable text PDF or DOCX from Word, Google Docs, or Overleaf.", "File: " + (meta.filename || ""));
      } else if (["png","jpg","jpeg","webp","bmp","tif","tiff","pptx","doc"].includes(ftype)) {
        add("warning", "File Format", `'.${ftype}' is not ideal for online job portals.`, "Convert your final resume to a clean text-based .pdf or .docx before applying.", `Uploaded as .${ftype}`);
      }
      if (meta.hasMultiColumn) add("warning", "ATS Compatibility", "Multi-column layout detected in PDF.", "Single-column resumes parse more reliably across ATS tools.");
      if (meta.hasTables) add("warning", "ATS Compatibility", "Tables detected inside document.", "Replace layout tables with plain headings and tab stops.");
      if (meta.hasHeaderFooterText) add("info", "ATS Compatibility", "Text found inside document header/footer.", "Keep contact info in the main body top section; some parsers skip headers/footers.");
      const pages = meta.pageCount || 1;
      if (info.isStudent && pages > 1) add("warning", "Length & Pages", `Spans ${pages} pages; students/freshers should aim for 1 page.`, "Trim filler and older school details to fit on one page.", `${pages} pages`);
      else if (!info.isStudent && pages > 2) add("warning", "Length & Pages", `Spans ${pages} pages; aim for 1-2 pages.`, "Condense roles older than 10 years.", `${pages} pages`);
    }

    if (!info.email) {
      add("error", "Contact Info", "No email address found.", "Place a clear email address right under your name.");
    } else {
      const local = info.email.split("@")[0].toLowerCase();
      const digits = (local.match(/\d/g) || []).length;
      if (BAD_EMAIL_WORDS.some(w => local.includes(w)) || digits >= 5) {
        add("info", "Contact Info", `Email '${info.email}' may look informal.`, "Use a simple format like firstname.lastname@gmail.com.", info.email);
      }
    }

    if (!info.phone) add("warning", "Contact Info", "No phone number found.", "Add your phone number with country code.");
    if (!info.hasLinkedin) add("warning", "Online Presence", "No LinkedIn profile URL found.", "Add your custom LinkedIn URL (linkedin.com/in/yourname).");
    if (!info.hasGithub && !info.hasPortfolio && isTech) add("warning", "Online Presence", "No GitHub or portfolio link found.", "Add github.com/yourname with 2-3 documented projects.");

    if (info.wordCount < 150) add("error", "Content Length", `Resume is too short (${info.wordCount} words).`, "Aim for 300-650 words with project details and outcomes.", `${info.wordCount} words`);
    else if (info.wordCount < 280) add("warning", "Content Length", `Resume is slightly thin (${info.wordCount} words).`, "Add 2-3 impact bullets to each top project or role.", `${info.wordCount} words`);
    else if (info.isStudent && info.wordCount > 750) add("warning", "Content Length", `Long for a student resume (${info.wordCount} words).`, "Target 350-650 crisp words.", `${info.wordCount} words`);
    else if (info.wordCount > 1100) add("warning", "Content Length", `Very long (${info.wordCount} words).`, "Keep bullets to 1-2 lines each.", `${info.wordCount} words`);

    const sec = info.sections;
    if (!sec.Education) add("error", "Missing Section", "Education section not detected.", "Add an Education heading with degree, college, year, and CGPA.");
    else if (info.isStudent && !info.gpa) add("info", "Education", "No GPA/CGPA mentioned.", "Include it if 7.0/10 (or 3.0/4.0) or higher.");
    if (!sec.Skills) add("error", "Missing Section", "Skills section not detected.", "Add a Technical Skills section grouped by category.");
    if (info.isStudent) {
      if (!sec.Projects) add("error", "Missing Section", "No Projects section found.", "Add 2-4 projects with tech stack, links, and measurable results.");
      if (!sec.Experience && !info.hasInternship) add("info", "Experience", "No internship or work experience section found.", "Use projects, hackathons, open-source PRs, or club roles to show experience.");
    } else if (!sec.Experience) {
      add("error", "Missing Section", "Experience section not detected.", "Add reverse-chronological work experience with impact bullets.");
    }
    if (!sec.Summary) add("warning", "Missing Section", "No Summary or Objective section.", "Add a 2-line summary naming your target role and top skills.");
    if (!sec.Certifications && !sec.Achievements) add("info", "Bonus Sections", "No Certifications or Achievements section.", "Consider adding relevant certs, hackathon wins, or contest ratings.");

    const weakFound = Object.keys(WEAK_PHRASES).filter(p => lower.includes(p)).map(p => p.trim());
    if (weakFound.length) {
      const ex = weakFound.slice(0, 4).map(w => `"${w}"`).join(", ");
      add("warning", "Weak Language", `Passive phrases found: ${ex}.`, "Start bullets with Built, Engineered, Reduced, Automated, or Led.", ex);
    }

    const weakBullets = info.bullets.filter(b => WEAK_BULLET_START.test(b));
    if (weakBullets.length) add("warning", "Bullet Quality", `${weakBullets.length} bullet(s) start with weak phrasing.`, "Open the Rewrites tab for stronger versions.", weakBullets[0].slice(0, 90));
    if (info.bulletCount === 0 && info.wordCount >= 180) add("warning", "Readability", "No bullet points detected.", "Break dense paragraphs into concise 1-2 line bullets.");
    const longBullets = info.bullets.filter(b => b.split(/\s+/).length > 32);
    if (longBullets.length) add("info", "Readability", `${longBullets.length} bullet(s) exceed 32 words.`, "Keep bullets punchy (12-25 words).", longBullets[0].slice(0, 90) + "...");

    if (info.strongVerbsFound.length < 4) add("warning", "Action Verbs", `Only ${info.strongVerbsFound.length} strong action verb(s) found.`, "Use varied verbs like Designed, Implemented, Optimized, Launched.");
    const overused = Object.entries(info.strongVerbCounts).filter(([, c]) => c >= 4).map(([v, c]) => `${v} (${c}x)`);
    if (overused.length) add("info", "Action Verbs", `Repeated verbs: ${overused.slice(0, 4).join(", ")}.`, "Swap repeats with synonyms (e.g., Built -> Engineered / Launched).", overused.slice(0, 4).join(", "));

    if (info.metricCount === 0) add(info.isStudent ? "warning" : "error", "Quantified Impact", "No measurable numbers/metrics found.", "Use XYZ format: Accomplished [X] as measured by [Y], by doing [Z].");
    else if (info.metricCount < 3) add("info", "Quantified Impact", `Only ${info.metricCount} metric(s) found.`, "Aim for numbers in 3-5 bullets (%, users, latency, team size).");

    if (info.firstPersonCount >= 2) {
      const ex = info.firstPersonExamples.map(w => `"${w}"`).join(", ");
      add("warning", "Writing Tone", `First-person pronouns used (${info.firstPersonCount}x): ${ex}.`, "Drop 'I', 'my', and 'we' in resume bullets.", ex);
    }

    const cliches = CLICHES.filter(c => new RegExp("(?<![a-zA-Z])" + escapeRegex(c) + "(?![a-zA-Z])").test(lower));
    if (cliches.length) {
      const ex = cliches.slice(0, 4).map(c => `"${c}"`).join(", ");
      add("info", "Overused Buzzwords", `Cliches found: ${ex}.`, "Replace generic adjectives with concrete proof.", ex);
    }

    if (info.typos.length) {
      const ex = info.typos.slice(0, 5).map(([w, c]) => `"${w}" -> "${c}"`).join(", ");
      add(info.typos.length >= 3 ? "error" : "warning", "Spelling & Typos", `Possible typo(s): ${ex}.`, "Proofread carefully before sending.", ex);
    }

    if (!info.hasDates && (sec.Experience || sec.Education)) add("warning", "Dates", "No dates found for Education or Experience.", "Add month and year ranges (e.g., Jun 2024 - Aug 2024).");
    else if (info.dateStyles.length > 1) add("info", "Formatting Consistency", `Mixed date formats: ${info.dateStyles.join(" and ")}.`, "Pick one format (like 'Mon YYYY') throughout.");

    if (/<(?:div|span|table|tr|td|img|script|style)[^>]*>/i.test(text)) add("warning", "ATS Compatibility", "Raw HTML tags detected.", "Export cleanly from Word, Google Docs, or LaTeX.");
    if (/[│┃║╔╗╚╝╠╣╦╩╬]{2,}/.test(text)) add("warning", "ATS Compatibility", "ASCII table characters detected.", "Remove border boxes and tables.");

    if (info.skills.length < 4) add("warning", "Skills", `Only ${info.skills.length} recognized skill(s) detected.`, "List the languages, frameworks, and tools you have used.");
    const stuffed = Object.entries(info.skillCounts).filter(([, c]) => c >= 8).map(([k, v]) => `${k} (${v}x)`);
    if (stuffed.length) add("info", "Keyword Stuffing Risk", `Repeated keywords: ${stuffed.slice(0, 3).join(", ")}.`, "Use each skill naturally where you applied it.");

    const order = { error: 0, warning: 1, info: 2 };
    issues.sort((a, b) => (order[a.severity] ?? 3) - (order[b.severity] ?? 3));
    return issues;
  }

  function tokenizeSimple(text) {
    return (text.toLowerCase().match(/[a-z][a-z0-9+#.\-]{1,}/g) || [])
      .map(t => t.replace(/[.\-]+$/g, ""))
      .filter(t => !STOPWORDS.has(t) && t.length >= 2);
  }

  function tfidfCosine(text1, text2) {
    const t1 = tokenizeSimple(text1);
    const t2 = tokenizeSimple(text2);
    if (!t1.length || !t2.length) return 0;
    const addBigrams = arr => {
      const c = {};
      for (const w of arr) c[w] = (c[w] || 0) + 1;
      for (let i = 0; i < arr.length - 1; i++) {
        const bg = arr[i] + "_" + arr[i + 1];
        c[bg] = (c[bg] || 0) + 1;
      }
      return c;
    };
    const c1 = addBigrams(t1);
    const c2 = addBigrams(t2);
    const vocab = new Set([...Object.keys(c1), ...Object.keys(c2)]);
    let dot = 0, n1 = 0, n2 = 0;
    for (const term of vocab) {
      const df = (c1[term] ? 1 : 0) + (c2[term] ? 1 : 0);
      const idf = Math.log(3 / (df + 1)) + 1;
      const v1 = c1[term] ? (1 + Math.log(c1[term])) * idf : 0;
      const v2 = c2[term] ? (1 + Math.log(c2[term])) * idf : 0;
      dot += v1 * v2;
      n1 += v1 * v1;
      n2 += v2 * v2;
    }
    if (!n1 || !n2) return 0;
    const raw = dot / (Math.sqrt(n1) * Math.sqrt(n2));
    return Math.max(0, Math.min(100, ((raw - 0.04) / 0.48) * 100));
  }

  function matchJobDescription(resumeText, jdText) {
    if (!jdText || !jdText.trim()) return null;
    const jdSkills = extractSkills(jdText, TECH_SKILLS);
    const resSkills = new Set(extractSkills(resumeText, TECH_SKILLS));
    const matchedSkills = jdSkills.filter(s => resSkills.has(s));
    const missingSkills = jdSkills.filter(s => !resSkills.has(s));
    const skillScore = jdSkills.length ? (matchedSkills.length / jdSkills.length) * 100 : null;

    const jdTokens = tokenizeSimple(jdText);
    const freq = {};
    for (const t of jdTokens) freq[t] = (freq[t] || 0) + 1;
    const jdKeywords = Object.entries(freq).sort((a, b) => b[1] - a[1]).slice(0, 22).map(x => x[0]);
    const resLow = resumeText.toLowerCase();
    const matchedKw = jdKeywords.filter(kw => new RegExp("(?<![a-z0-9])" + escapeRegex(kw) + "(?![a-z0-9])").test(resLow));
    const missingKw = jdKeywords.filter(kw => !matchedKw.includes(kw));
    const kwScore = jdKeywords.length ? (matchedKw.length / jdKeywords.length) * 100 : 50;

    const semScore = tfidfCosine(resumeText, jdText);
    const finalRaw = skillScore !== null ? skillScore * 0.45 + semScore * 0.40 + kwScore * 0.15 : semScore * 0.65 + kwScore * 0.35;

    return {
      matchScore: Math.max(0, Math.min(100, Math.round(finalRaw))),
      skillScore: skillScore !== null ? Math.round(skillScore) : null,
      semanticScore: Math.round(semScore),
      keywordScore: Math.round(kwScore),
      matchedSkills,
      missingSkills: missingSkills.slice(0, 20),
      matchedKeywords: matchedKw.slice(0, 15),
      missingKeywords: missingKw.slice(0, 12),
    };
  }

  function generateFeedback(info, issues, matchData, meta) {
    const positives = [];
    const m = meta || {};
    if (!m.usedOcr && ["pdf","docx","txt","md"].includes((m.fileType || "").toLowerCase())) {
      positives.push(`Selectable ${m.fileType.toUpperCase()} format - easy for ATS parsers to read.`);
    }
    if (!m.hasMultiColumn && !m.hasTables) positives.push("Single-column structure without layout tables.");
    if (info.email) positives.push("Contact email detected clearly.");
    if (info.phone) positives.push("Phone number included.");
    if (info.hasLinkedin) positives.push("LinkedIn profile URL included.");
    if (info.hasGithub) positives.push("GitHub profile URL included.");
    if (info.sections.Summary) positives.push("Summary/Objective section present.");
    if (info.sections.Projects) positives.push("Projects section present.");
    if (info.sections.Certifications) positives.push("Certifications section present.");
    if (info.gpa) positives.push(`Academic score listed (${info.gpa}).`);
    if (info.metricCount >= 4) positives.push(`Strong quantification (${info.metricCount} metrics found).`);
    else if (info.metricCount >= 2) positives.push(`Good start on metrics (${info.metricCount} found).`);
    if (info.strongVerbsFound.length >= 8) positives.push(`Good action verb variety (${info.strongVerbsFound.length} verbs).`);
    if (info.skills.length >= 10) positives.push(`${info.skills.length} recognized skills detected.`);
    if (info.wordCount >= 300 && info.wordCount <= 700) positives.push(`Good length (${info.wordCount} words).`);
    if (!info.typos.length) positives.push("No common spelling mistakes detected.");
    if (matchData && matchData.matchScore >= 70) positives.push(`Strong job match (${matchData.matchScore}%).`);
    if (!positives.length) positives.push("Resume loaded - follow Priority Fixes below to improve your score.");

    const priorityActions = [];
    for (const iss of issues) {
      if (iss.severity === "error") priorityActions.push({ impact: "HIGH", title: iss.category, detail: iss.fix || iss.message });
    }
    if (matchData && matchData.missingSkills.length) {
      priorityActions.push({ impact: "HIGH", title: "Close Job Skill Gaps", detail: "Add if you know them: " + matchData.missingSkills.slice(0, 6).join(", ") + "." });
    }
    for (const iss of issues) {
      if (iss.severity === "warning" && priorityActions.length < 5) {
        priorityActions.push({ impact: "MEDIUM", title: iss.category, detail: iss.fix || iss.message });
      }
    }

    const bulletRewrites = [];
    for (const b of info.bullets) {
      if (bulletRewrites.length >= 6) break;
      const wm = b.match(WEAK_BULLET_START);
      const hasNum = /\d/.test(b);
      if (!wm && hasNum) continue;
      const reasons = [];
      if (wm) reasons.push(`weak start "${wm[1]}"`);
      if (!hasNum) reasons.push("missing number/metric");
      const bl = b.toLowerCase();
      let verbs = "Built / Engineered / Implemented";
      for (const [kws, v] of CONTEXT_VERBS) {
        if (kws.some(k => bl.includes(k))) { verbs = v; break; }
      }
      const lead = verbs.split("/")[0].trim();
      const rest = wm ? b.slice(wm[0].length).replace(/^[\s:,–\-]+/, "") : (b.length > 1 && b[1] === b[1].toLowerCase() ? b[0].toLowerCase() + b.slice(1) : b);
      const improved = `${lead} ${rest.replace(/\.+$/, "")}${hasNum ? "." : ", achieving [X% faster / N users / Y% improvement]."}`;
      bulletRewrites.push({ original: b, reason: reasons.join(" & "), suggestedVerbs: verbs, better: improved });
    }

    const atsChecklist = [
      { label: "Selectable text (not scanned image)", ok: !m.usedOcr },
      { label: "Standard format (PDF or DOCX)", ok: ["pdf","docx"].includes((m.fileType || "txt").toLowerCase()) },
      { label: "Single-column layout", ok: !m.hasMultiColumn },
      { label: "No layout tables", ok: !m.hasTables },
      { label: "Contact outside headers/footers", ok: !m.hasHeaderFooterText },
      { label: "Email address detected", ok: Boolean(info.email) },
      { label: "Phone number detected", ok: Boolean(info.phone) },
      { label: "Education & Skills headings", ok: Boolean(info.sections.Education && info.sections.Skills) },
      { label: "Dates included on entries", ok: Boolean(info.hasDates) },
      { label: "No common typos", ok: info.typos.length === 0 },
    ];

    return { positives, priorityActions: priorityActions.slice(0, 5), bulletRewrites, atsChecklist };
  }

  function analyze(text, mode, meta, jdText) {
    const info = extractInfo(text, mode || "auto");
    const issues = checkQuality(text, info, meta || {});
    const matchData = matchJobDescription(text, jdText || "");
    const feedback = generateFeedback(info, issues, matchData, meta || {});

    let quality = 100;
    for (const i of issues) quality -= i.severity === "error" ? 12 : i.severity === "warning" ? 5 : 2;
    quality = Math.max(0, Math.min(100, quality));
    const completeness = info.completenessScore;
    const atsPassed = feedback.atsChecklist.filter(c => c.ok).length;
    const ats = Math.round((atsPassed / feedback.atsChecklist.length) * 100);
    const overall = matchData
      ? Math.round(quality * 0.30 + completeness * 0.20 + ats * 0.20 + matchData.matchScore * 0.30)
      : Math.round(quality * 0.40 + completeness * 0.32 + ats * 0.28);

    return {
      text, meta: meta || {}, info, issues, matchData, feedback,
      scores: { overall, quality, completeness, ats, atsPassed, atsTotal: feedback.atsChecklist.length, jobMatch: matchData ? matchData.matchScore : null },
    };
  }

  global.ResumeAnalyzer = { analyze };
})(window);
