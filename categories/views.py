from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render, redirect
from django.views import View
from accounts.models import ArtisanProfile
from .forms import ArtisanSpecialtyForm, NewCategoryForm
from .models import ArtisanSpecialty


class ArtisanSpecialtyView(LoginRequiredMixin, View):
    template_name = 'categories/artisan_specialties.html'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not request.user.is_artisan:
            messages.error(request, 'این صفحه مخصوص سازندگان است.')
            return redirect('accounts:dashboard')
        return super().dispatch(request, *args, **kwargs)

    def _get_artisan(self, request):
        artisan, _ = ArtisanProfile.objects.get_or_create(user=request.user)
        return artisan

    def get(self, request):
        artisan = self._get_artisan(request)
        return render(request, self.template_name, {
            'form': ArtisanSpecialtyForm(artisan=artisan),
            'new_category_form': NewCategoryForm(),
            'current_specialties': artisan.specialties.select_related('category').all(),
        })

    def post(self, request):
        artisan = self._get_artisan(request)
        action = request.POST.get('action', 'save_specialties')

        if action == 'add_category':
            new_category_form = NewCategoryForm(request.POST)
            if new_category_form.is_valid():
                category = new_category_form.save()
                ArtisanSpecialty.objects.get_or_create(artisan=artisan, category=category)
                messages.success(
                    request,
                    f'کتگوری «{category.name}» ثبت شد و پس از تأیید مدیر برای همه فعال می‌شود.',
                )
                return redirect('categories:artisan_specialties')

            return render(request, self.template_name, {
                'form': ArtisanSpecialtyForm(artisan=artisan),
                'new_category_form': new_category_form,
                'current_specialties': artisan.specialties.select_related('category').all(),
                'show_add_form': True,
            })

        form = ArtisanSpecialtyForm(request.POST, artisan=artisan)
        if form.is_valid():
            form.save()
            messages.success(request, 'تخصص‌های شما بروزرسانی شد.')
            return redirect('categories:artisan_specialties')

        return render(request, self.template_name, {
            'form': form,
            'new_category_form': NewCategoryForm(),
            'current_specialties': artisan.specialties.select_related('category').all(),
        })
