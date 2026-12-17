from decimal import Decimal

# backend/rendements/serializers.py
from rest_framework import serializers

from .models import ParametresRendement


class TrancheSerializer(serializers.Serializer):
    jusqua = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    note = serializers.DecimalField(max_digits=4, decimal_places=2)


class ParametresRendementSerializer(serializers.ModelSerializer):
    def validate_coefficients_difficulte(self, valeur):
        """Les 5 coefficients (1 très facile … 5 très difficile), chacun > 0."""
        resultat = {}
        for niveau in '12345':
            brut = (valeur or {}).get(niveau, (valeur or {}).get(int(niveau)))
            try:
                nombre = Decimal(str(brut).replace(',', '.'))
            except Exception:
                raise serializers.ValidationError(f'Difficulté {niveau} : un nombre est attendu.')
            if not Decimal('0') < nombre <= Decimal('99'):
                raise serializers.ValidationError(f'Difficulté {niveau} : un coefficient supérieur à 0 est attendu.')
            resultat[niveau] = str(nombre.quantize(Decimal('0.01')))
        return resultat

    def to_representation(self, instance):
        donnees = super().to_representation(instance)
        donnees['coefficients_difficulte'] = {str(k): str(v) for k, v in instance.coefficients().items()}
        return donnees

    tranches_reprise = TrancheSerializer(many=True)

    class Meta:
        model = ParametresRendement
        fields = ['heures_par_jour', 'note_objectif', 'note_max', 'note_critere_min', 'note_critere_max', 'total_avec_controle', 'total_avec_reprise', 'coefficients_difficulte',
                  'tranches_reprise', 'modifie_le']

    def to_internal_value(self, donnees):
        valeurs = super().to_internal_value(donnees)
        if 'tranches_reprise' in valeurs:   # stocké en JSON : nombres simples
            valeurs['tranches_reprise'] = [
                {'jusqua': float(t['jusqua']) if t['jusqua'] is not None else None, 'note': float(t['note'])}
                for t in valeurs['tranches_reprise']
            ]
        return valeurs
