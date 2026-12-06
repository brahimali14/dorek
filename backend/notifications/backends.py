"""Backend e-mail de démonstration : affiche les e-mails en clair dans le terminal (UTF-8, arabe lisible),
au lieu du format MIME encodé en base64 du backend console de Django."""
import re
import sys
import threading

from django.core.mail.backends.base import BaseEmailBackend

LINE = "=" * 72
CODE_RE = re.compile(r">>>\s+(\d{6})\s+<<<")


def _write(text):
    """Écrit en UTF-8 même si la console Windows est en cp1252 (sinon l'arabe fait planter l'envoi)."""
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(text.encode("utf-8", errors="replace"))
        buffer.flush()
    else:
        sys.stdout.write(text)
        sys.stdout.flush()


class ReadableConsoleBackend(BaseEmailBackend):
    _lock = threading.RLock()

    def send_messages(self, messages):
        with self._lock:
            for m in messages:
                parts = [f"\n{LINE}\n  E-MAIL (mode demonstration, non envoye)\n  A     : {', '.join(m.to)}\n  Objet : {m.subject}\n"]
                code = CODE_RE.search(m.body)
                if code:  # ligne en ASCII pur : lisible dans n'importe quel terminal
                    parts.append(f"\n  ######  CODE DE VERIFICATION : {code.group(1)}  ######\n")
                parts.append(f"{'-' * 72}\n{m.body}\n")
                for att in m.attachments:
                    name = att[0] if isinstance(att, tuple) else getattr(att, "filename", "piece jointe")
                    parts.append(f"[piece jointe : {name}]\n")
                parts.append(f"{LINE}\n")
                _write("".join(parts))
        return len(messages)
