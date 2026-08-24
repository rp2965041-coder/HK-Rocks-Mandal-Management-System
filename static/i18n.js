
const HK_TRANSLATIONS = {
  en: {},
  mr: {
    "Dashboard":"डॅशबोर्ड","Members":"सदस्य","Contributions":"वर्गणी","Expenditure":"खर्च",
    "Events":"कार्यक्रम","Polls":"मतदान","Gallery":"गॅलरी","History":"इतिहास",
    "Announcements":"सूचना","Meetings":"बैठका","Suggestions":"सूचना / कल्पना",
    "Budgets":"बजेट","Vendors":"विक्रेते","Documents":"दस्तऐवज","Audit Logs":"बदल नोंदी",
    "Login Accounts":"लॉगिन खाती","Change Password":"पासवर्ड बदला","Settings":"सेटिंग्ज",
    "Back":"मागे","Save":"जतन करा","Cancel":"रद्द करा","Edit":"संपादित करा","Delete":"हटवा",
    "Action":"कृती","Add":"जोडा","Add Member":"सदस्य जोडा","Add Contribution":"वर्गणी जोडा",
    "Add Expenditure":"खर्च जोडा","Member Login":"सदस्य लॉगिन","Upcoming Events":"आगामी कार्यक्रम",
    "Announcements":"सूचना","Mandal History":"मंडळाचा इतिहास","Financial Transparency":"आर्थिक पारदर्शकता",
    "Total Contribution":"एकूण वर्गणी","Total Expenditure":"एकूण खर्च",
    "Remaining Balance":"शिल्लक रक्कम","Collection Progress":"वर्गणी प्रगती",
    "Traditional • Modern • Premium • Professional":"पारंपरिक • आधुनिक • उत्कृष्ट • व्यावसायिक",
    "Official Contribution Receipt":"अधिकृत वर्गणी पावती","Receipt No.":"पावती क्रमांक",
    "Received From":"कडून प्राप्त","Date":"दिनांक","Amount":"रक्कम","Payment Type":"देयक प्रकार",
    "Transaction ID":"व्यवहार क्रमांक","Status":"स्थिती","Full Name":"पूर्ण नाव","Username":"वापरकर्ता नाव",
    "Password":"पासवर्ड","Role":"भूमिका","Current Password":"सध्याचा पासवर्ड",
    "New Password":"नवीन पासवर्ड","Confirm New Password":"नवीन पासवर्ड पुन्हा लिहा",
    "Create Login Account":"लॉगिन खाते तयार करा","Create":"तयार करा","Language":"भाषा","Our Members":"आमचे सदस्य","Public Site":"सार्वजनिक संकेतस्थळ","Login":"लॉगिन","Logout":"बाहेर पडा","Ganpati Bappa Morya!":"गणपती बाप्पा मोरया!",
    "Logo":"लोगो","Select Logo Image":"लोगो फोटो निवडा","Choose image from gallery or browser":"गॅलरी किंवा ब्राउझरमधून फोटो निवडा",
    "Public profile":"सार्वजनिक प्रोफाइल","No":"नाही","Yes":"होय"
  }
};
function hkLang(){ return localStorage.getItem("hkr_lang") || "en"; }
function tr(text){
  const lang=hkLang(); return (HK_TRANSLATIONS[lang] && HK_TRANSLATIONS[lang][text]) || text;
}
function applyTranslations(root=document){
  const lang=hkLang();
  document.documentElement.lang=lang;
  document.querySelectorAll("[data-i18n]").forEach(el=>{
    const key=el.dataset.i18n;
    el.textContent=tr(key);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach(el=>{
    el.placeholder=tr(el.dataset.i18nPlaceholder);
  });
  const btn=document.getElementById("languageToggle");
  if(btn) btn.textContent=lang==="mr" ? "English" : "मराठी";
}
function toggleLanguage(){
  localStorage.setItem("hkr_lang", hkLang()==="mr" ? "en" : "mr");
  applyTranslations();
  if(typeof window.render==="function") window.render();
  if(typeof window.refreshLanguage==="function") window.refreshLanguage();
}
document.addEventListener("DOMContentLoaded",()=>applyTranslations());
