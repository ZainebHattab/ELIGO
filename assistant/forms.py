from pathlib import Path

from django import forms

from .models import KnowledgeSource
from .services import ALLOWED_UPLOAD_SUFFIXES, MAX_UPLOAD_BYTES

# First bytes of each allowed type, so a renamed .exe is not accepted as a .pdf.
PDF_MAGIC = b"%PDF-"


class KnowledgeSourceForm(forms.ModelForm):
    class Meta:
        model = KnowledgeSource
        fields = ("title", "file", "source_url", "scheme", "program")

    def clean_file(self):
        file = self.cleaned_data["file"]
        if not file:
            return file
        suffix = Path(file.name).suffix.lower()
        if suffix not in ALLOWED_UPLOAD_SUFFIXES:
            raise forms.ValidationError(f"Only {', '.join(ALLOWED_UPLOAD_SUFFIXES)} files are accepted.")
        if file.size > MAX_UPLOAD_BYTES:
            raise forms.ValidationError(f"The file is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
        if file.size == 0:
            raise forms.ValidationError("The file is empty.")
        head = file.read(2048)
        file.seek(0)
        if suffix == ".pdf" and not head.startswith(PDF_MAGIC):
            raise forms.ValidationError("This file is not a real PDF.")
        if suffix in (".txt", ".md"):
            if b"\x00" in head:
                raise forms.ValidationError("This file is not a text file.")
            try:
                head.decode("utf-8")
            except UnicodeDecodeError as exc:
                if exc.start < len(head) - 4:  # a multi-byte char cut at the end of the sample is fine
                    raise forms.ValidationError("Text files must be UTF-8.") from exc
        return file

    def clean(self):
        data = super().clean()
        program, scheme = data.get("program"), data.get("scheme")
        if program and scheme and program.scheme_id != scheme.pk:
            self.add_error("scheme", "This program belongs to another scheme. Leave the scheme empty or pick its own.")
        return data
