"""Urdu speech to Roman Urdu text. Two routes: from Urdu script, and from a phonetic transcript (vowels included).
Common words come from a word list; everything else from spelling rules. Add your own words in roman_words.json."""
import json
import re
from functools import lru_cache
from .core import ROOT

# Urdu script -> the spelling people use when typing
WORDS = """
ہے hai|ہیں hain|ہوں hoon|ہو ho|تھا tha|تھی thi|تھے thay|گا ga|گی gi|گے gay|کا ka|کی ki|کے ke|کو ko|سے se|میں mein|پر par|پہ pe|نے ne|تک tak|اور aur|یا ya|لیکن lekin|مگر magar|کیونکہ kyunke|تو to|بھی bhi|ہی hi|نہیں nahi|نہ na|مت mat|جی ji|ہاں haan
یہ yeh|وہ woh|اس is|ان in|جو jo|جس jis|جن jin|کون kaun|کیا kya|کیوں kyun|کب kab|کہاں kahan|کیسے kaise|کیسا kaisa|کیسی kaisi|کتنا kitna|کتنی kitni|کتنے kitne|یہاں yahan|وہاں wahan|ایسا aisa|ایسے aise|ایسی aisi|ویسے waise|جیسے jaise|جب jab|تب tab|اب ab|ابھی abhi|پھر phir|کبھی kabhi|ہمیشہ hamesha
آپ aap|ہم hum|تم tum|مجھے mujhe|ہمیں hamein|تمہیں tumhein|میرا mera|میری meri|میرے mere|ہمارا hamara|ہماری hamari|ہمارے hamare|آپکا aapka|آپکی aapki|تمہارا tumhara|اپنا apna|اپنی apni|اپنے apne|خود khud|سب sab|کوئی koi|کچھ kuch|بہت bohat|زیادہ zyada|کم kam|تھوڑا thora|بس bas|صرف sirf|ہر har|دوسرا doosra|دوسری doosri|پہلا pehla|پہلی pehli|پہلے pehle|تیسرا teesra|تیسری teesri|بعد baad|ساتھ saath|لیے liye|لئے liye|بغیر baghair|بارے baare|طرف taraf|طرح tarah|وجہ wajah
کر kar|کرنا karna|کرتا karta|کرتی karti|کرتے karte|کریں karein|کرو karo|کیے kiye|کیجیے kijiye|ہوا hua|ہوئی hui|ہوئے huay|ہوتا hota|ہوتی hoti|ہوتے hote|ہونا hona|گیا gaya|گئی gayi|گئے gaye|جانا jana|جاتا jata|جاتی jati|جاتے jate|جائے jaye|آنا aana|آیا aaya|آئی aayi|آئے aaye|آتا aata|آتی aati|آتے aate|دیا diya|دی di|دیں dein|دینا dena|دیتا deta|دیتے dete|لیا liya|لی li|لینا lena|لیتے lete|رہا raha|رہی rahi|رہے rahe|رہتا rehta|رہنا rehna|سکتا sakta|سکتی sakti|سکتے sakte|چاہیے chahiye|چاہتا chahta|چاہتے chahte|دیکھ dekh|دیکھیں dekhein|دیکھا dekha|دیکھنا dekhna|سنیں sunein|سنا suna|بتا bata|بتایا bataya|بتائیں batayein|بولا bola|کہا kaha|کہتے kehte|کہنا kehna|سمجھ samajh|سمجھا samjha|سوچ soch|سوچا socha|سیکھا seekha|سیکھنا seekhna|شروع shuru|ختم khatam|بنا bana|بنایا banaya|بنانا banana|بناتے banate|ملا mila|ملتا milta|ملتی milti|ملے mile|رکھیں rakhein|رکھا rakha|خریدا khareeda|خریدیں khareedein|بیچا becha|بیچتے bechte
اللہ Allah|السلام Assalam|سلام salam|علیکم alaikum|وعلیکم Walaikum|شکریہ shukriya|انشاءاللہ inshaAllah|ماشاءاللہ mashaAllah|الحمدللہ Alhamdulillah|خدا khuda|پاکستان Pakistan|کراچی Karachi|لاہور Lahore|اسلام Islam|آباد abad|اردو Urdu
کام kaam|بات baat|باتیں baatein|وقت waqt|دن din|رات raat|سال saal|مہینے mahine|ہفتے hafte|آج aaj|کل kal|صبح subah|شام shaam|گھر ghar|لوگ log|لوگوں logon|دنیا duniya|زندگی zindagi|دل dil|خواب khwab|محنت mehnat|کامیابی kamyabi|کامیاب kamyab|ناکامی nakami|سفر safar|راستہ rasta|منزل manzil|یقین yaqeen|ہمت himmat|صبر sabr|شوق shauq|محبت mohabbat|عزت izzat|سچ sach|جھوٹ jhoot|غلطی ghalti|غلط ghalat|صحیح sahi|اچھا acha|اچھی achi|اچھے ache|برا bura|بڑا bara|بڑی bari|بڑے bare|چھوٹا chota|چھوٹی choti|چھوٹے chote|نیا naya|نئی nayi|نئے naye|پرانا purana|آسان aasan|مشکل mushkil|ضروری zaroori|ضرورت zaroorat|خاص khaas|اصل asal|اصلی asli|نقلی naqli|سوال sawal|جواب jawab|مسئلہ masla|حل hal|طریقہ tareeqa|چیز cheez|چیزیں cheezein|قیمت qeemat|پیسے paise|پیسہ paisa|روپے rupay|لاکھ lakh|ہزار hazaar|سو so|کروڑ crore|سونا sona|سونے sone|چاندی chandi|ہیرا heera|ہیرے heere|انگوٹھی angoothi|زیور zewar|زیورات zewraat|دکان dukaan|گاہک gahak|کاروبار karobar|نوکری naukri|کمپنی company|بھائی bhai|بہن behan|ماں maa|باپ baap|والد walid|والدہ walida|دوست dost|دوستو dosto|دوستوں doston|بچے bachay|استاد ustaad|پہاڑ pahar|دریا darya|وادی waadi|برف barf|خوبصورت khoobsurat
ایک aik|دو do|تین teen|چار chaar|پانچ paanch|چھ chay|سات saat|آٹھ aath|نو nau|دس das|بیس bees|پچاس pachaas
بزنس business|ویڈیو video|ویڈیوز videos|فون phone|موبائل mobile|فالو follow|شیئر share|لائک like|کمنٹ comment|لنک link|آن on|آف off|لائن line|آنلائن online|سیل sale|کسٹمر customer|پروڈکٹ product|ڈیزائن design|کوالٹی quality|برانڈ brand|مارکیٹ market|مارکیٹنگ marketing|ٹیم team|پلان plan|سٹارٹ start|سٹوری story|ریل reel|انسٹاگرام Instagram|فیس face|بک book|یوٹیوب YouTube|آرڈر order|ڈیلیوری delivery|فری free|ٹائم time|پرائس price|ٹپس tips|پرابلم problem|اسکول school|یونیورسٹی university|سٹوڈنٹ student|انٹرنیٹ internet|ویب web|سائٹ site|ای e|میل mail
کہ ke|آویل avail|آویلی avail|ارائیول arrival|آرائیول arrival|ہلو hello|ہیلو hello|محمد Muhammad|نیو new|ائیر year|ایئر year|فلیٹ flat|اوپر upar|نیچے neeche|فوری fori|فورا foran|فوراً foran|فوراں foran|طور tor|تمام tamam|پتا pata|پتہ pata|لگانے lagane|لگانا lagana|جا ja|جائیں jayein|سیٹ set|اویل avail|اویلی avail|بل bal|اویلیبل available|پروڈکس products|پروڈکٹس products|وزٹ visit
تینکیو thank you|تنکیو thank you|ٹینکیو thank you|تھنکیو thank you|تھینکیو thank you|تھینک thank|یو you|فاؤنڈر founder|سی c|او o|سیریز series|ایپیسوڈ episode|اپیسوڈ episode|کامرس commerce|کومرس commerce|ایکامرس ecommerce|بزنسز businesses|بیسک basic|مس miss|مسٹیک mistake|مسٹیکس mistakes|پلس plus|پلیز please|کنورجن conversion|ایشو issue|ایشوز issues|ڈسکاؤنٹ discount|کوپن coupon|کوڈ code|شاپنگ shopping|آفر offer|آفرز offers|ڈیل deal|فیملی family|پیج page|پوسٹ post|گولڈ gold|سلور silver|ڈائمنڈ diamond|رنگز rings|رنگ rang|جیولری jewellery|گفٹ gift|ویڈنگ wedding|کلیکشن collection
عرصے arsay|عرصہ arsa|سارے saare|ساری saari|سارا saara|پاس paas|آگے aage|بڑھے barhe|بہتر behtar|درست durust|والا wala|والے wale|والی wali|ہوگا hoga|ہوگی hogi|ہوں hoon|دیکھتے dekhte|ایسے aise|پورا poora|پوری poori|دوران dauran|ذریعے zariye|خریداری khareedari|شادی shaadi|عید Eid|رمضان Ramzan
مجھ mujh|تجھ tujh|تجھے tujhe|اسے usay|انہیں unhein|کسی kisi|کسے kise|جسے jise|جنہیں jinhein|کوئی koi|سبھی sabhi|اتنا itna|اتنی itni|اتنے itne|جتنا jitna|جتنے jitne|جیسا jaisa|جیسی jaisi|جیسے jaise|ویسے waise|ویسا waisa|ادھر idhar|اندر andar|باہر bahar|سامنے samne|پیچھے peeche|درمیان darmiyan|شاید shayad|ضرور zaroor|بلکل bilkul|بالکل bilkul
سمجھ samajh|سمجھا samjha|سمجھے samjhe|سمجھتے samajhte|سمجھتا samajhta|سمجھو samjho|سکھا sikha|سیکھا seekha|سیکھنا seekhna|سیکھ seekh|لگتا lagta|لگتی lagti|لگتے lagte|لگا laga|لگے lage|لگی lagi|لگ lag|ڈھونڈ dhoond|ڈھونڈنا dhoondna|کھینچ kheench|نکال nikaal|نکلا nikla|نکلے nikle|کھڑے kharay|کھڑا khara|کھڑی khari|بیٹھے baithe|بیٹھا baitha|بیٹھی baithi|چلا chala|چلے chale|چلو chalo|چلتے chalte|چلتا chalta|رکھا rakha|رکھنا rakhna|رکھتے rakhte|ملا mila|ملے mile|ملی mili|ملتا milta|ملتے milte|ملتی milti|بتاؤں bataun|بتاؤ batao|بتایا bataya|بتائیں batayein|جاؤ jao|آؤ aao|سنو suno|سنا suna|دیکھو dekho|دیکھ dekh|دیکھا dekha|لکھا likha|پڑھا parha|پڑھنا parhna|بدل badal|بدلنا badalna|بدلا badla|شروعات shuruaat
ہاتھ haath|آنکھ aankh|آنکھیں aankhein|چاند chaand|سورج suraj|یار yaar|دوست dost|دوستوں doston|بھائی bhai|بہن behan|بیٹا beta|بیٹی beti|ماں maa|باپ baap|والد walid|والدہ walida|بچے bachay|بچہ bacha|بچوں bachon|خاندان khandan|شادی shaadi|محبت mohabbat|عشق ishq|پیار pyar|دکھ dukh|خوشی khushi|غم gham|درد dard|امید umeed|یقین yaqeen|ہمت himmat|حوصلہ hosla|محنت mehnat|کامیاب kamyab|ناکام nakaam|ناکامی nakaami|مشکل mushkil|مشکلات mushkilat|آسان asaan|غلط ghalat|غلطی ghalti|صحیح sahi|سچ sach|جھوٹ jhoot|مرضی marzi|عمل amal|سفر safar|منزل manzil|راستہ rasta|راستے raste|شہر shehar|ملک mulk|قوم qaum|عزت izzat|نام naam|پیسہ paisa|پیسے paise|قیمت qeemat|مفت muft|خرید khareed|خریدنا khareedna|بیچنا bechna|نوکری naukri|کاروبار karobar|دکان dukaan|سوال sawal|جواب jawab|مسئلہ masla|مسئلے maslay|طریقہ tareeqa|طریقے tareeqe|وجہ wajah|مطلب matlab|مثال misaal|قدم qadam|ہدف hadaf|دھاگا dhaaga|پتا pata|پتہ pata|پانی paani|کھانا khana|چائے chai|کتاب kitaab|سکول school|استاد ustaad
پروڈیکٹ product|پروڈکٹس products|جولری jewellery|جیولری jewellery|گفٹنگ gifting|گفٹ gift|شارٹ short|جرنی journey|سینئر senior|منٹورز mentors|منٹور mentor|کوالٹی quality|سٹریٹجی strategy|اسٹریٹجی strategy|بیسک basic|بیسکلی basically|میجر major|اینڈ end|یوزر user|انٹرپرینیور entrepreneur|سٹارٹ start|اسٹارٹ start|سٹارٹپ startup|ٹیم team|ٹائم time|پرابلم problem|سلوشن solution|آئیڈیا idea|پلان plan|گول goal|فیوچر future|سکسیس success|فیل fail|کیمرہ camera|ایڈیٹنگ editing|انسٹاگرام Instagram|فیسبک Facebook|یوٹیوب YouTube|گوگل Google|کانفرنس conference|ایونٹ event|سٹیج stage|کسٹمرز customers|ڈیزائن design|پرائس price|ڈسکاؤنٹ discount|ڈلیوری delivery|آرڈر order|سروس service|کمپنی company|آفس office|میٹنگ meeting
"""
# how rule-made spellings are usually written instead
FIX = dict(x.split(":") for x in """
he:hai hen:hain hai:hai hun:hoon me:mein men:mein main:main ye:yeh yah:yeh vah:woh vo:woh wo:woh nahin:nahi nahi:nahi kyon:kyun kyonki:kyunke kyunki:kyunke bahut:bohat bahot:bohat
ham:hum tum:tum hamen:hamein tumhen:tumhein ek:aik chhe:chay aur:aur lie:liye liye:liye gae:gaye gaya:gaya gai:gayi hue:huay hui:hui jyada:zyada jyaada:zyada zyada:zyada chahie:chahiye chaahie:chahiye chahiye:chahiye
jindagi:zindagi jindagee:zindagi jaruri:zaroori jarur:zaroor jaroori:zaroori jaroor:zaroor jarurat:zaroorat jaroorat:zaroorat cheej:cheez chij:cheez cheejen:cheezein roj:roz aavaj:awaaz aavaaj:awaaz awaj:awaaz bajar:bazaar baajaar:bazaar bazar:bazaar hajar:hazaar hajaar:hazaar
phir:phir fir:phir phayda:faida fayda:faida faayda:faida saph:saaf saaph:saaf sirph:sirf siraf:sirf taraph:taraf maph:maaf maaph:maaf
khud:khud khush:khush galti:ghalti galat:ghalat gam:gham bagair:baghair kaam:kaam kam:kam vakt:waqt wakt:waqt yakin:yaqeen yakeen:yaqeen kimat:qeemat keemat:qeemat tarika:tareeqa tareeka:tareeqa mehanat:mehnat mahnat:mehnat kamyabi:kamyabi savaal:sawal saval:sawal javaab:jawab javab:jawab
achchha:acha achchhi:achi achchhe:ache achha:acha achhi:achi bada:bara badi:bari bade:bare badee:bari thoda:thora thodi:thori thoda:thora chhota:chota chhoti:choti chhote:chote pahla:pehla pahle:pehle pahli:pehli pahala:pehla pahale:pehle rahta:rehta rahte:rehte kahte:kehte kahna:kehna bahan:behan
salaam:salam assalaam:Assalam alaikum:alaikum vaalaikum:walaikum shukriya:shukriya allaah:Allah allah:Allah insha:insha masha:masha pakistaan:Pakistan pakistan:Pakistan karaachi:Karachi karachi:Karachi lahaur:Lahore laahaur:Lahore urdu:Urdu
bijnes:business bijanes:business bizness:business biznes:business vidiyo:video vidio:video veediyo:video veedio:video vidiyoz:videos phon:phone fon:phone mobail:mobile pholo:follow folo:follow sheyar:share sheyr:share shear:share laik:like kament:comment kamment:comment link:link onlain:online aanlain:online aunlain:online sel:sale kastamar:customer kastmar:customer prodakt:product produkt:product dijain:design dizain:design kvaaliti:quality kvaliti:quality kwaliti:quality braind:brand brend:brand maarket:market market:market marketing:marketing maarketing:marketing teem:team tim:team plan:plan plaan:plan staart:start start:start stori:story storee:story reel:reel ril:reel instagraam:Instagram instagram:Instagram phesbuk:Facebook fesbuk:Facebook yootyoob:YouTube yutyub:YouTube ordar:order aurdar:order dilivari:delivery phri:free free:free taim:time taaim:time prais:price praais:price tips:tips problam:problem prablam:problem skool:school skul:school yunivarsiti:university yoonivarsitee:university stoodent:student student:student intarnet:internet vebsait:website websait:website kampani:company kampanee:company men:mein
""".split())
LETTERS = {"ب": "b", "پ": "p", "ت": "t", "ٹ": "t", "ث": "s", "ج": "j", "چ": "ch", "ح": "h", "خ": "kh", "د": "d", "ڈ": "d", "ذ": "z", "ر": "r",
           "ڑ": "r", "ز": "z", "ژ": "zh", "س": "s", "ش": "sh", "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "غ": "gh", "ف": "f", "ق": "q", "ک": "k",
           "ك": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n", "ہ": "h", "ه": "h", "ة": "h"}
DIGITS = {**{chr(0x6F0 + i): str(i) for i in range(10)}, **{chr(0x660 + i): str(i) for i in range(10)}, **{chr(0x966 + i): str(i) for i in range(10)},
          "۔": ".", "؟": "?", "،": ",", "؛": ";", "٪": "%", chr(0x964): "."}


@lru_cache(maxsize=1)
def _lexicon():
    words = dict(p.split(" ", 1) for p in re.split(r"[|\n]", WORDS) if p.strip())
    fix = dict(FIX)
    own = ROOT / "roman_words.json"
    if own.is_file():
        for k, v in json.loads(own.read_text(encoding="utf-8")).items():
            words[k] = v
            fix[k.lower()] = v
    return words, fix


def phrases(words):
    """Words the speech model splits or that only make sense together. words: [{word, start, end, ...}]"""
    JOIN = {("islam", "alaikum"): "Assalam-o-Alaikum", ("assalam", "alaikum"): "Assalam-o-Alaikum", ("avail", "bal"): "available", ("mein", "hoon"): "main hoon", ("e", "commerce"): "ecommerce", ("c", "o"): "CEO",
            **{("web", x): "website" for x in ("site", "set", "sit")}}
    out = []
    for w in words:
        a, core, b = _split(w["word"])
        last = _split(out[-1]["word"])[1].lower() if out else ""
        if (last, core.lower()) in JOIN:
            out[-1] = {**out[-1], **{k: v for k, v in w.items() if k not in ("word", "start")}, "word": JOIN[(last, core.lower())] + b}
            continue
        if re.fullmatch(r"\d+", core) and "%" in b and re.fullmatch(r"f[ai]*l[aie]*(t|k|ght)", last):
            out[-1] = {**out[-1], "word": "flat"}
        out.append(w)
    return out


def fix_names(words, names):
    """Spell names the way the user gave them: a word with the same consonants as a given name becomes that name."""
    bones = lambda s: re.sub(r"(.)\1+", r"\1", re.sub(r"[^a-z]|[aeiouyh]", "", s.lower()))
    known = {v.lower() for v in _lexicon()[0].values()}
    for n in re.split(r"[,\s]+", names or ""):
        for w in words:
            a, core, b = _split(w["word"])
            if n and core.lower() not in known and len(core) > 3 and (core.lower() == n.lower() or len(bones(n)) >= 2 and bones(core) == bones(n) and core[:1].lower() == n[:1].lower()):
                w["word"] = a + n + b
    return words


def _split(word):
    """(punctuation before, core, punctuation after) with digits and punctuation converted."""
    word = "".join(DIGITS.get(c, c) for c in word)
    m = re.match(r"^([^\w]*)(.*?)([^\w]*)$", word, re.S)
    return m.groups()


def _finish(core, a, b):
    _, fix = _lexicon()
    return a + fix.get(core.lower(), core) + b


def from_urdu(word):
    a, core, b = _split(re.sub(r"[\u064B-\u0652\u0670\u200c\u200f]", "", word))
    words, _ = _lexicon()
    if core in words:
        return a + words[core] + b
    out, n = [], len(core)
    vowel = lambda s: bool(s) and s[-1][-1] in "aeiou"
    for i, ch in enumerate(core):
        nxt, last = core[i + 1] if i + 1 < n else "", i == n - 1
        if ch in "اأ":
            s = "a" if i or nxt not in "یو" else ""
        elif ch == "آ":
            s = "aa" if not i else "a"
        elif ch == "و":
            s = "w" if i == 0 and nxt else "o" if not vowel(out) else "w"
        elif ch in "یي":
            s = "y" if i == 0 and nxt else "i" if last or not vowel(out) else "y"
        elif ch == "ے":
            s = "e" if not vowel(out) else "y"
        elif ch == "ں":
            s = "n"
        elif ch == "ھ":
            s = "h"
        elif ch in "ئؤءع":
            s = "" if out and vowel(out) else "a" if ch == "ع" else ""
        else:
            s = LETTERS.get(ch, ch)
        cons = bool(s) and s[0] not in "aeiou"
        if cons and ch != "ھ" and out and not vowel(out) and not (last and i >= 2 and len(out) >= 3):
            out.append("a")  # short vowels are not written in Urdu; 'a' is the most common one
        if s:
            out.append(s)
    return _finish("".join(out), a, b)


# Phonetic route. Code points instead of characters: that script never appears in this project's files or output.
_C = {0x15: "k", 0x16: "kh", 0x17: "g", 0x18: "gh", 0x19: "n", 0x1A: "ch", 0x1B: "ch", 0x1C: "j", 0x1D: "jh", 0x1E: "n", 0x1F: "t", 0x20: "th",
      0x21: "d", 0x22: "dh", 0x23: "n", 0x24: "t", 0x25: "th", 0x26: "d", 0x27: "dh", 0x28: "n", 0x2A: "p", 0x2B: "ph", 0x2C: "b", 0x2D: "bh",
      0x2E: "m", 0x2F: "y", 0x30: "r", 0x32: "l", 0x35: "w", 0x36: "sh", 0x37: "sh", 0x38: "s", 0x39: "h",
      0x58: "q", 0x59: "kh", 0x5A: "gh", 0x5B: "z", 0x5C: "r", 0x5D: "rh", 0x5E: "f", 0x5F: "y"}
_NUKTA = {"k": "q", "kh": "kh", "g": "gh", "j": "z", "d": "r", "dh": "rh", "ph": "f"}
_V = {0x05: "a", 0x06: "aa", 0x07: "i", 0x08: "ee", 0x09: "u", 0x0A: "oo", 0x0B: "ri", 0x0D: "e", 0x0F: "e", 0x10: "ai", 0x11: "o", 0x13: "o", 0x14: "au"}
_M = {0x3E: "aa", 0x3F: "i", 0x40: "ee", 0x41: "u", 0x42: "oo", 0x43: "ri", 0x45: "e", 0x47: "e", 0x48: "ai", 0x49: "o", 0x4B: "o", 0x4C: "au"}


def from_phonetic(word):
    a, core, b = _split(word)
    syl = []  # [consonant, vowel]; vowel None = unwritten short 'a', "" = no vowel
    for ch in core:
        o = ord(ch) - 0x900
        if o in _C:
            syl.append([_C[o], None])
        elif o == 0x3C and syl:
            syl[-1][0] = _NUKTA.get(syl[-1][0], syl[-1][0])
        elif o in _V:
            syl.append(["", _V[o]])
        elif o in _M and syl:
            syl[-1][1] = _M[o]
        elif o == 0x4D and syl:
            syl[-1][1] = ""
        elif o in (0x01, 0x02):
            if syl and syl[-1][1] is None:
                syl[-1][1] = "a"
            syl.append(["n", ""])
        elif not 0 <= o < 0x80:
            syl.append([ch, ""])
    n = len(syl)
    for i in range(n - 1, 0, -1):  # silent short 'a': at the end, and between two voiced syllables
        if syl[i][1] is None:
            nxt = syl[i + 1][1] if i + 1 < n else None
            prev = syl[i - 1][1]
            if i == n - 1 or (nxt not in (None, "") and prev != "" and syl[i + 1][0]):
                syl[i][1] = ""
    vowels = sum(1 for _, v in syl if v != "")
    out = ""
    for i, (c, v) in enumerate(syl):
        v = "a" if v is None else v
        if v == "aa" and not (vowels == 1 and i < n - 1) and not (i == 0 and not c):
            v = "a"
        if i == n - 1 and v in ("ee", "oo"):
            v = {"ee": "i", "oo": "u"}[v]
        out += c + v
    out = re.sub(r"(.)\1\1+", r"\1\1", out)
    return _finish(out, a, b)


def to_roman(word):
    if re.search(r"[\u0900-\u097F]", word):
        return from_phonetic(word)
    if re.search(r"[\u0600-\u06FF]", word):
        return from_urdu(word)
    return _finish(*(lambda p: (p[1], p[0], p[2]))(_split(word)))
