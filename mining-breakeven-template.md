# Exemple de seuil électrique pour un mineur

Cet exemple conserve les unités AUD/kWh du projet initial. Adaptez puissance, hashrate, frais de pool et devise à votre équipement. Le seuil obtenu reste une estimation utilisant les statistiques réseau.

**Avant de copier :** remplacez les quatre identifiants par ceux de votre registre Home Assistant. Les identifiants ci-dessous correspondent aux noms anglais initiaux. Une installation nouvellement créée en français peut avoir des identifiants traduits. Le capteur de frais porte normalement le suffixe `_144_blocks`.

Les quatre entrées doivent être disponibles et dater de moins de 900 secondes. Adaptez cette durée si vous choisissez un intervalle de collecte supérieur à cinq minutes. Une entrée absente ou ancienne rend le résultat indisponible ; elle ne devient pas un seuil nul valide.

```yaml
template:
  - sensor:
      - name: "Mining Break-Even kWh Price"
        unique_id: mempool_mining_break_even_kwh_price
        unit_of_measurement: "AUD/kWh"
        icon: mdi:flash-alert
        availability: >-
          {% set required = ['sensor.mempool_block_height',
                             'sensor.mempool_btc_price',
                             'sensor.mempool_network_hashrate',
                             'sensor.mempool_avg_block_fees_144_blocks'] %}
          {% set ns = namespace(ok=true) %}
          {% for entity in required %}
            {% set fetched = as_timestamp(state_attr(entity, 'last_success'), 0) %}
            {% if not has_value(entity) or fetched <= 0 or as_timestamp(now()) - fetched > 900 %}
              {% set ns.ok = false %}
            {% endif %}
          {% endfor %}
          {{ ns.ok
             and states('sensor.mempool_block_height') | int(0) > 0
             and state_attr('sensor.mempool_btc_price', 'aud') | float(0) > 0
             and states('sensor.mempool_network_hashrate') | float(0) > 0
             and states('sensor.mempool_avg_block_fees_144_blocks') | float(-1) >= 0 }}
        state: >-
          {% set miner_watts = 3500.0 %}
          {% set miner_ths = 272.0 %}
          {% set pool_fee = 0.02 %}
          {% set height = states('sensor.mempool_block_height') | int(0) %}
          {% set price = state_attr('sensor.mempool_btc_price', 'aud') | float(0) %}
          {% set network = states('sensor.mempool_network_hashrate') | float(0) %}
          {% set fees = states('sensor.mempool_avg_block_fees_144_blocks') | float(0) %}
          {% if height > 0 and price > 0 and network > 0 and miner_watts > 0 %}
            {% set subsidy = 50.0 / (2 ** (height // 210000)) %}
            {% set share = (miner_ths * 1e12) / (network * 1e18) %}
            {% set revenue = 144.0 * share * (subsidy + fees) * (1.0 - pool_fee) * price %}
            {{ (revenue / ((miner_watts / 1000.0) * 24.0)) | round(4, 'floor') }}
          {% else %}
            {{ 0 }}
          {% endif %}
```

Le zéro du dernier bloc sert uniquement à garder un calcul défini lorsque des entrées sont absentes ; la condition `availability` masque alors le résultat. L'arrondi se fait vers le bas à quatre décimales au lieu d'augmenter le seuil au centime supérieur.
