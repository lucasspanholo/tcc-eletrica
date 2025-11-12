from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('novo-projeto/', views.novo_projeto, name='novo_projeto'),
    path('projeto/<int:projeto_id>/', views.detalhes_projeto, name='detalhes_projeto'),
    path('projeto/<int:projeto_id>/processar/', views.processar_projeto, name='processar_projeto'),
    path('resultado/<int:resultado_id>/', views.resultado_projeto, name='resultado_projeto'),
    path('projetos/', views.listar_projetos, name='listar_projetos'),
    path("projeto/<int:projeto_id>/pdf/", views.gerar_pdf_resultados, name="gerar_pdf_resultados"),
]