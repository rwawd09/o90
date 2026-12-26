# أفق OFOQ

تطبيق ويب (PWA) لأسعار صرف العملات في المناطق السورية، مربوط بمشروع Firebase `ofoq-c7618`.

## الملفات
| الملف | الوظيفة |
|---|---|
| `index.html` | التطبيق كاملاً |
| `sw.js` | فتح التطبيق دون إنترنت |
| `firebase.json` | إعدادات النشر على Firebase Hosting |
| `android-icon/` | صور أيقونة تطبيق أندرويد |

## النشر على GitHub Pages مع الأسعار التلقائية
1. ارفع كل الملفات، ومنها مجلد `.github` المخفي (الملف `.github/workflows/rates.yml`).
2. سجّل في https://api-v2.sp-today.com/api-dashboard/signup وانسخ المفتاح. راجع أولاً أي خطة تسمح بتطبيق فيه إعلانات.
3. Settings ← Secrets and variables ← Actions ← New repository secret، الاسم `SPTODAY_API_KEY`.
4. Settings ← Pages ← Source ← **GitHub Actions**.
5. تبويب Actions ← rates-and-deploy ← Run workflow. بعدها تعمل المهمة كل ساعة تقريباً.
6. في Firebase Console: Authentication ← Settings ← Authorized domains، أضف `USERNAME.github.io`.

لا تضع المفتاح في أي ملف. الأسعار التلقائية لدمشق فقط (دون الذهب)، وتحل محل اليدوية فيها ما دامت أحدث من 48 ساعة.

## النشر على Firebase Hosting
```
firebase deploy --only hosting --project ofoq-c7618
```

## الحماية (مهم قبل النشر)
رمز PIN ظاهر في الكود ولا يحمي البيانات. الحماية تكون من Firebase:

1. عطّل إنشاء الحسابات: Authentication ← Settings ← User actions.
2. اقصر الكتابة على المدير في قواعد Firestore، مع وضع UID المدير (يظهر في لوحة التحكم بعد الدخول):

```
function isAdmin() { return request.auth != null && request.auth.uid == "ADMIN_UID"; }
match /rates/{id}    { allow read: if true; allow write: if isAdmin(); }
match /ads/{id}      { allow read: if true; allow write: if isAdmin(); }
match /settings/{id} { allow read: if true; allow write: if isAdmin(); }
```

## لوحة التحكم
اضغط على الشعار 5 مرات متتالية، أو أضف `#admin` إلى آخر الرابط.


## مراقبة الأسعار في نسخة Android
- يراقب التطبيق طلبات الأسعار التي ينفذها بنفسه عبر `fetch` و`XMLHttpRequest`، ويسجل حالة الطلب ووقته.
- عند وصول ملف الأسعار، يقارن الأسعار لكل محافظة وعملة، ويسجل التغيرات محلياً (حتى 200 قراءة لكل عملة)، ويرسل إشعاراً عند اكتشاف تغير.
- يعيد التطبيق فحص مصدر الأسعار كل دقيقة أثناء عمله، وعند العودة إلى الواجهة.
- تظل وتيرة تحديث المصدر الفعلية محكومة بجدولة `rates.yml` ومصدر SP-Today؛ الفحص كل دقيقة لا يعني أن المصدر نفسه يغير الأسعار كل دقيقة.
- المراقبة الحالية تتبع اتصالات أُفُق وبيانات الأسعار التي يستلمها؛ لا تفتح صفحات SP-Today داخل WebView مخفي ولا تتجاوز واجهة API أو شروط استخدامها.
