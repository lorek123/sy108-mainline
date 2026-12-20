'use strict';
'require view';
'require rpc';
'require ui';
'require poll';

var callStatus = rpc.declare({object : 'udx.vpn', method : 'status'});
var callSet = rpc.declare({object : 'udx.vpn', method : 'set', params : [ 'travel', 'dns' ]});

function mib(v) {
    return v == null ? '-' : (v / 1048576).toFixed(1) + ' MiB';
}

function tunnelText(st) {
    if (!st.up)
        return _('Down (it starts when the mobile connection is up)');
    if (st.handshake_age == null)
        return _('Up, no handshake with the peer yet');
    if (st.handshake_age > 180)
        return _('Up, but the last handshake was %d s ago').format(st.handshake_age);
    return _('Connected, last handshake %d s ago').format(st.handshake_age);
}

return view.extend({
    load : function() {
        return L.resolveDefault(callStatus(), {});
    },

    apply : function(args) {
        ui.showModal(_('Applying'), [ E('p', {'class' : 'spinning'}, _('Reconfiguring the network...')) ]);
        return callSet(args.travel, args.dns).then(function(res) {
            ui.hideModal();
            if (!res || !res.ok)
                ui.addNotification(null, E('p', (res && res.message) || _('Request failed')), 'danger');
            return callStatus();
        }).catch(function(e) {
            ui.hideModal();
            ui.addNotification(null, E('p', e.message), 'danger');
        });
    },

    render : function(st) {
        var self = this;
        var rows = {};
        function row(key, label) {
            rows[key] = E('td', {'class' : 'td left'});
            return E('tr', {'class' : 'tr'}, [ E('td', {'class' : 'td left', 'width' : '33%'}, label), rows[key] ]);
        }
        var dnsInput = E('input', {'type' : 'text', 'class' : 'cbi-input-text', 'placeholder' : '10.0.0.1'});
        var toggle = E('button', {'class' : 'btn cbi-button'});
        var problem = E('div', {'class' : 'alert-message warning', 'style' : 'display:none'});

        function update(s) {
            st = s || {};
            rows.mode.textContent = st.travel ? _('On: clients use only the tunnel') : _('Off: clients use the mobile connection directly');
            rows.tunnel.textContent = tunnelText(st);
            rows.transfer.textContent = _('%s received, %s sent').format(mib(st.rx_bytes), mib(st.tx_bytes));
            rows.key.textContent = st.public_key || '-';
            if (document.activeElement !== dnsInput)
                dnsInput.value = st.dns || '';
            dnsInput.disabled = !!st.travel;
            toggle.textContent = st.travel ? _('Turn travel mode off') : _('Turn travel mode on');
            toggle.className = 'btn cbi-button ' + (st.travel ? 'cbi-button-reset' : 'cbi-button-apply');
            toggle.disabled = !st.travel && !!st.problem;
            problem.style.display = (!st.travel && st.problem) ? '' : 'none';
            problem.textContent = _('Travel mode cannot be turned on yet: %s.').format(st.problem || '');
        }

        toggle.addEventListener('click', function() {
            var args = {travel : !st.travel};
            if (!st.travel && dnsInput.value && dnsInput.value !== st.dns)
                args.dns = dnsInput.value;
            self.apply(args).then(update);
        });
        var saveDns = E('button', {'class' : 'btn cbi-button cbi-button-save', 'click' : function() {
            self.apply({dns : dnsInput.value}).then(update);
        }}, _('Save'));

        var view = E('div', {'class' : 'cbi-map'}, [
            E('h2', _('Travel VPN')),
            E('div', {'class' : 'cbi-map-descr'}, [
                _('With travel mode on, Wi-Fi and USB clients reach the internet only through the WireGuard tunnel "vpn", and their DNS queries go to the server inside it. If the tunnel is down they get no internet, rather than falling back to the mobile connection. '),
                _('Set the peer and the tunnel address in '),
                E('a', {'href' : L.url('admin/network/network')}, _('Network > Interfaces > vpn')),
                _(': allowed IPs must include 0.0.0.0/0.')
            ]),
            problem,
            E('div', {'class' : 'cbi-section'}, [
                E('table', {'class' : 'table'}, [
                    row('mode', _('Travel mode')),
                    row('tunnel', _('Tunnel')),
                    row('transfer', _('Traffic')),
                    row('key', _('This device\'s public key'))
                ])
            ]),
            E('div', {'class' : 'cbi-section'}, [
                E('div', {'class' : 'cbi-value'}, [
                    E('label', {'class' : 'cbi-value-title'}, _('DNS server inside the tunnel')),
                    E('div', {'class' : 'cbi-value-field'}, [ dnsInput, ' ', saveDns ])
                ]),
                E('div', {'class' : 'cbi-value'}, [
                    E('label', {'class' : 'cbi-value-title'}, _('Travel mode')),
                    E('div', {'class' : 'cbi-value-field'}, [ toggle ])
                ])
            ])
        ]);
        update(st);
        poll.add(function() {
            return L.resolveDefault(callStatus(), null).then(function(s) {
                if (s)
                    update(s);
            });
        }, 5);
        return view;
    },

    handleSave : null,
    handleSaveApply : null,
    handleReset : null
});
