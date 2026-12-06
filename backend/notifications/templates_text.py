"""Gabarits des notifications (titre, corps) en arabe, français et anglais.

Variables disponibles selon le cas : name, code, date, time, commune, address, guichet,
document, link, missing, days, until, rating_link.
"""

TEMPLATES = {
    "verify_email": {
        "ar": ("رمز التأكيد: {code} – دورك", "مرحبا {name}،\nرمز تأكيد حسابك على منصة دورك:\n\n    >>>  {code}  <<<\n\nأدخل هذا الرمز في الموقع (صالح 30 دقيقة).\nأو اضغط على هذا الرابط (صالح 24 ساعة):\n{link}"),
        "fr": ("Code de vérification : {code} – Dorek", "Bonjour {name},\nVotre code de vérification Dorek :\n\n    >>>  {code}  <<<\n\nSaisissez-le sur le site (valable 30 minutes).\nOu cliquez sur ce lien (valable 24 h) :\n{link}"),
        "en": ("Verification code: {code} – Dorek", "Hello {name},\nYour Dorek verification code:\n\n    >>>  {code}  <<<\n\nEnter it on the website (valid for 30 minutes).\nOr click this link (valid for 24 h):\n{link}"),
    },
    "password_reset": {
        "ar": ("إعادة تعيين كلمة المرور – دورك", "مرحبا {name}،\nلإعادة تعيين كلمة المرور، اضغط على الرابط التالي (صالح ساعة واحدة):\n{link}"),
        "fr": ("Réinitialisation du mot de passe – Dorek", "Bonjour {name},\nPour choisir un nouveau mot de passe, cliquez sur ce lien (valable 1 h) :\n{link}"),
        "en": ("Password reset – Dorek", "Hello {name},\nTo choose a new password, click this link (valid for 1 h):\n{link}"),
    },
    "agent_activation": {
        "ar": ("تفعيل حساب العون – دورك", "مرحبا {name}،\nتم إنشاء حسابك كعون شباك في بلدية {commune} (الشباك {guichet}).\nاختر كلمة المرور عبر الرابط التالي:\n{link}"),
        "fr": ("Activation de votre compte agent – Dorek", "Bonjour {name},\nVotre compte d'agent a été créé pour la commune de {commune} (guichet {guichet}).\nChoisissez votre mot de passe ici :\n{link}"),
        "en": ("Activate your agent account – Dorek", "Hello {name},\nYour agent account was created for {commune} (counter {guichet}).\nChoose your password here:\n{link}"),
    },
    "booking_confirmed": {
        "ar": ("تأكيد موعدك {code}", "مرحبا {name}،\nتم تأكيد موعدك:\n• الوثيقة: {document}\n• التاريخ: {date} على الساعة {time}\n• المكان: بلدية {commune} – الشباك {guichet}\n• العنوان: {address}\n• رمز الموعد: {code}\nقدّم رمز QR المرفق أو الرمز للعون. احضر قبل 15 دقيقة مع كل الوثائق:\n{missing}"),
        "fr": ("Confirmation de votre rendez-vous {code}", "Bonjour {name},\nVotre rendez-vous est confirmé :\n• Document : {document}\n• Date : {date} à {time}\n• Lieu : commune de {commune} – guichet {guichet}\n• Adresse : {address}\n• Code : {code}\nPrésentez le QR code joint ou le code à l'agent. Venez 15 minutes avant avec toutes les pièces :\n{missing}"),
        "en": ("Your appointment {code} is confirmed", "Hello {name},\nYour appointment is confirmed:\n• Document: {document}\n• Date: {date} at {time}\n• Place: {commune} – counter {guichet}\n• Address: {address}\n• Code: {code}\nShow the attached QR code or the code to the agent. Arrive 15 minutes early with all documents:\n{missing}"),
    },
    "reminder": {
        "ar": ("تذكير: موعدك غدا {code}", "مرحبا {name}،\nنذكرك بموعدك يوم {date} على الساعة {time} في بلدية {commune} (الشباك {guichet}).\nالوثائق المطلوبة:\n{missing}"),
        "fr": ("Rappel : votre rendez-vous {code}", "Bonjour {name},\nRappel de votre rendez-vous le {date} à {time}, commune de {commune} (guichet {guichet}).\nPièces à apporter :\n{missing}"),
        "en": ("Reminder: your appointment {code}", "Hello {name},\nReminder of your appointment on {date} at {time} in {commune} (counter {guichet}).\nDocuments to bring:\n{missing}"),
    },
    "cancelled": {
        "ar": ("إلغاء الموعد {code}", "مرحبا {name}،\nتم إلغاء موعدك المقرر يوم {date} على الساعة {time}."),
        "fr": ("Annulation du rendez-vous {code}", "Bonjour {name},\nVotre rendez-vous du {date} à {time} a bien été annulé."),
        "en": ("Appointment {code} cancelled", "Hello {name},\nYour appointment on {date} at {time} has been cancelled."),
    },
    "rescheduled": {
        "ar": ("تغيير موعدك {code}", "مرحبا {name}،\nموعدك الجديد: {date} على الساعة {time} في بلدية {commune} (الشباك {guichet}). الرمز لم يتغير: {code}"),
        "fr": ("Rendez-vous {code} déplacé", "Bonjour {name},\nVotre nouveau créneau : {date} à {time}, commune de {commune} (guichet {guichet}). Le code reste le même : {code}"),
        "en": ("Appointment {code} rescheduled", "Hello {name},\nYour new slot: {date} at {time} in {commune} (counter {guichet}). The code is unchanged: {code}"),
    },
    "waitlist_offer": {
        "ar": ("تحرر موعد! – دورك", "مرحبا {name}،\nتحرر موعد يوم {date} في بلدية {commune} للوثيقة: {document}.\nلديك ساعتان لحجزه:\n{link}"),
        "fr": ("Un créneau s'est libéré – Dorek", "Bonjour {name},\nUn créneau s'est libéré le {date} à {commune} pour : {document}.\nVous avez 2 heures pour le réserver :\n{link}"),
        "en": ("A slot is now free – Dorek", "Hello {name},\nA slot became free on {date} in {commune} for: {document}.\nYou have 2 hours to book it:\n{link}"),
    },
    "incomplete": {
        "ar": ("ملفك ناقص – {code}", "مرحبا {name}،\nلم يكتمل ملفك اليوم. الوثائق الناقصة:\n{missing}\nاحجز موعدا جديدا عندما تكون جاهزا:\n{link}"),
        "fr": ("Dossier incomplet – {code}", "Bonjour {name},\nVotre dossier n'a pas pu être déposé aujourd'hui. Pièces manquantes :\n{missing}\nRéservez un nouveau rendez-vous quand vous êtes prêt :\n{link}"),
        "en": ("Incomplete file – {code}", "Hello {name},\nYour file could not be submitted today. Missing documents:\n{missing}\nBook a new appointment when you are ready:\n{link}"),
    },
    "done": {
        "ar": ("تم إيداع ملفك – {code}", "مرحبا {name}،\nتم إيداع ملفك بنجاح. سنعلمك عندما تكون الوثيقة جاهزة.\nقيّم الخدمة من فضلك:\n{link}"),
        "fr": ("Dossier déposé – {code}", "Bonjour {name},\nVotre dossier a bien été déposé. Nous vous préviendrons quand le document sera prêt.\nMerci de noter le service :\n{link}"),
        "en": ("File submitted – {code}", "Hello {name},\nYour file has been submitted. We will let you know when the document is ready.\nPlease rate the service:\n{link}"),
    },
    "no_show_warning": {
        "ar": ("غياب عن الموعد {code}", "مرحبا {name}،\nلم تحضر لموعدك يوم {date} على الساعة {time}. تنبيه: الغياب مرتين خلال 60 يوما يوقف الحجز 7 أيام."),
        "fr": ("Absence au rendez-vous {code}", "Bonjour {name},\nVous ne vous êtes pas présenté à votre rendez-vous du {date} à {time}. Attention : deux absences en 60 jours suspendent la réservation pendant 7 jours."),
        "en": ("Missed appointment {code}", "Hello {name},\nYou did not attend your appointment on {date} at {time}. Note: two missed appointments within 60 days suspend booking for 7 days."),
    },
    "suspended": {
        "ar": ("توقيف الحجز مؤقتا", "مرحبا {name}،\nبسبب غيابين خلال 60 يوما، تم توقيف الحجز في حسابك حتى {until}."),
        "fr": ("Réservation suspendue", "Bonjour {name},\nSuite à deux absences en 60 jours, la réservation est suspendue sur votre compte jusqu'au {until}."),
        "en": ("Booking suspended", "Hello {name},\nAfter two missed appointments within 60 days, booking is suspended on your account until {until}."),
    },
    "expiry_alert": {
        "ar": ("وثيقتك تنتهي صلاحيتها قريبا", "مرحبا {name}،\nتنتهي صلاحية {document} بعد {days} يوما. يمكنك الآن حجز موعد التجديد:\n{link}"),
        "fr": ("Votre document expire bientôt", "Bonjour {name},\nVotre {document} expire dans {days} jours. Vous pouvez dès maintenant réserver le renouvellement :\n{link}"),
        "en": ("Your document expires soon", "Hello {name},\nYour {document} expires in {days} days. You can now book the renewal:\n{link}"),
    },
    "document_ready": {
        "ar": ("وثيقتك جاهزة للاستلام", "مرحبا {name}،\n{document} جاهزة للاستلام في بلدية {commune}. احجز موعد الاستلام:\n{link}"),
        "fr": ("Votre document est prêt", "Bonjour {name},\nVotre {document} est prêt au retrait à la commune de {commune}. Réservez le rendez-vous de retrait :\n{link}"),
        "en": ("Your document is ready", "Hello {name},\nYour {document} is ready for pickup in {commune}. Book the pickup appointment:\n{link}"),
    },
}
