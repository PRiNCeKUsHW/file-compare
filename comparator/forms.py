from django import forms

ACCEPTED_EXTENSIONS = ['.xml', '.txt', '.db']

class CompareForm(forms.Form):
    file_format = forms.ChoiceField(
        choices=[
            ('',     '— Select file format —'),
            ('.xml', 'XML  (.xml)'),
            ('.txt', 'TXT  (.txt)'),
            ('.db',  'SQLite DB  (.db)'),
        ],
        label='File Format',
    )
    previous_file = forms.FileField(label='Previous / Baseline File')
    current_file  = forms.FileField(label='Current / Newer File')

    def _validate_extension(self, field_name, expected_ext):
        import os
        f = self.cleaned_data.get(field_name)
        if f:
            _, ext = os.path.splitext(f.name.lower())
            if ext != expected_ext:
                raise forms.ValidationError(
                    f"Expected a {expected_ext} file but got '{ext}'. "
                    f"Please upload a file matching the selected format."
                )
        return f

    def clean(self):
        cleaned = super().clean()
        fmt = cleaned.get('file_format')
        if not fmt:
            self.add_error('file_format', 'Please select a file format.')
            return cleaned
        if cleaned.get('previous_file'):
            try:
                self._validate_extension('previous_file', fmt)
            except forms.ValidationError as e:
                self.add_error('previous_file', e)
        if cleaned.get('current_file'):
            try:
                self._validate_extension('current_file', fmt)
            except forms.ValidationError as e:
                self.add_error('current_file', e)
        return cleaned
