"""
comparator/views.py
"""
from django.http import HttpResponse
from django.shortcuts import render
from django.views import View

from .forms import CompareForm
from .services import compare, load_data, get_preview, records_to_csv_bytes, FIELDNAMES


class CompareView(View):
    template_name = 'comparator/index.html'

    def get(self, request):
        return render(request, self.template_name, {'form': CompareForm()})

    def post(self, request):
        form = CompareForm(request.POST, request.FILES)
        context = {'form': form}

        if not form.is_valid():
            return render(request, self.template_name, context)

        previous_file = form.cleaned_data['previous_file']
        current_file  = form.cleaned_data['current_file']

        # ── Generate previews BEFORE parsing (parsers may consume the stream) ──
        prev_preview = get_preview(previous_file, previous_file.name)
        previous_file.seek(0)
        curr_preview = get_preview(current_file, current_file.name)
        current_file.seek(0)

        # ── Parse & compare ──
        try:
            previous_data = load_data(previous_file, previous_file.name)
            current_file.seek(0)
            current_data  = load_data(current_file,  current_file.name)
        except (ValueError, Exception) as exc:
            context['error'] = f"Failed to parse files: {exc}"
            context['prev_preview'] = prev_preview
            context['curr_preview'] = curr_preview
            context['previous_filename'] = previous_file.name
            context['current_filename']  = current_file.name
            return render(request, self.template_name, context)

        records = compare(previous_data, current_data)
        request.session['comparison_records'] = records

        summary = {
            'new':      sum(1 for r in records if r['changes'] == 'new'),
            'removed':  sum(1 for r in records if r['changes'] == 'removed'),
            'modified': sum(1 for r in records if r['changes'] == 'modified'),
            'total':    len(records),
        }

        context.update({
            'records':           records,
            'summary':           summary,
            'fieldnames':        FIELDNAMES,
            'previous_filename': previous_file.name,
            'current_filename':  current_file.name,
            'prev_preview':      prev_preview,
            'curr_preview':      curr_preview,
            'file_format':       form.cleaned_data['file_format'],
        })
        return render(request, self.template_name, context)


class DownloadView(View):
    def get(self, request):
        records = request.session.get('comparison_records')
        if records is None:
            return HttpResponse("No comparison results. Run a comparison first.", status=400)
        csv_bytes = records_to_csv_bytes(records)
        response = HttpResponse(csv_bytes, content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="differences.csv"'
        return response
