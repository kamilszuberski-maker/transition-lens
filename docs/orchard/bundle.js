/* @ds-bundle: {"format":4,"namespace":"Orchard","components":[{"name":"Button"},{"name":"Link"},{"name":"Icon"},{"name":"Badge"},{"name":"NavBar"},{"name":"Tabs"},{"name":"SegmentedControl"},{"name":"Hero"},{"name":"Card"},{"name":"TilesGrid"},{"name":"ComparisonTable"},{"name":"TextField"},{"name":"Select"},{"name":"Checkbox"},{"name":"Switch"},{"name":"Modal"},{"name":"Toast"},{"name":"Footer"}]} */
(function () {
  'use strict';
  var React = window.React;
  if (!React) { return; }
  var h = React.createElement;
  var Fragment = React.Fragment;

  function cx() {
    var out = [];
    for (var i = 0; i < arguments.length; i++) { if (arguments[i]) { out.push(arguments[i]); } }
    return out.join(' ');
  }
  function rest(props, keys) {
    var o = {};
    for (var k in props) {
      if (Object.prototype.hasOwnProperty.call(props, k) && keys.indexOf(k) === -1) { o[k] = props[k]; }
    }
    return o;
  }
  var useId = React.useId || function () {
    var r = React.useRef(null);
    if (!r.current) { r.current = 'oc-' + Math.random().toString(36).slice(2, 9); }
    return r.current;
  };
  function useControlled(value, defaultValue, onChange) {
    var st = React.useState(defaultValue);
    var controlled = value !== undefined;
    var current = controlled ? value : st[0];
    function set(v) { if (!controlled) { st[1](v); } if (onChange) { onChange(v); } }
    return [current, set];
  }
  function toOptions(list) {
    return (list || []).map(function (o) { return typeof o === 'string' ? { value: o, label: o } : o; });
  }

  /* Icon: original line icons on a 24px grid, drawn in currentColor */
  var ICONS = {
    'chevron-right': [['path', { d: 'M9 5l7 7-7 7' }]],
    'chevron-left': [['path', { d: 'M15 5l-7 7 7 7' }]],
    'chevron-down': [['path', { d: 'M5 9l7 7 7-7' }]],
    'search': [['circle', { cx: 10.5, cy: 10.5, r: 6.5 }], ['path', { d: 'M15.5 15.5L20 20' }]],
    'bag': [['path', { d: 'M5.5 8.5h13l-1 11.5h-11z' }], ['path', { d: 'M9 8.5V7a3 3 0 0 1 6 0v1.5' }]],
    'user': [['circle', { cx: 12, cy: 8.5, r: 3.5 }], ['path', { d: 'M5 20c.8-3.6 3.6-5.5 7-5.5s6.2 1.9 7 5.5' }]],
    'menu': [['path', { d: 'M4 9h16M4 15h16' }]],
    'close': [['path', { d: 'M6 6l12 12M18 6L6 18' }]],
    'check': [['path', { d: 'M5 12.5l4.5 4.5L19 7.5' }]],
    'plus': [['path', { d: 'M12 5v14M5 12h14' }]],
    'minus': [['path', { d: 'M5 12h14' }]],
    'info': [['circle', { cx: 12, cy: 12, r: 9 }], ['path', { d: 'M12 11v5.5M12 7.75v.01' }]],
    'alert': [['path', { d: 'M10.3 4.6L3 17.5a2 2 0 0 0 1.7 3h14.6a2 2 0 0 0 1.7-3L13.7 4.6a2 2 0 0 0-3.4 0z' }], ['path', { d: 'M12 9.5V14M12 17.25v.01' }]],
    'arrow-up-right': [['path', { d: 'M8 16L16 8M9.5 8H16v6.5' }]]
  };
  function Icon(props) {
    var size = props.size || 24;
    var parts = ICONS[props.name] || ICONS.info;
    var a11y = props.title ? { role: 'img', 'aria-label': props.title } : { 'aria-hidden': 'true', focusable: 'false' };
    return h('svg', Object.assign({
      className: cx('oc-icon', props.className), width: size, height: size, viewBox: '0 0 24 24',
      fill: 'none', stroke: 'currentColor', strokeWidth: props.strokeWidth || 1.75,
      strokeLinecap: 'round', strokeLinejoin: 'round', style: props.style
    }, a11y), parts.map(function (p, i) { return h(p[0], Object.assign({ key: i }, p[1])); }));
  }
  Icon.names = Object.keys(ICONS);

  /* Button */
  function Button(props) {
    var variant = props.variant || 'primary';
    var size = props.size || 'md';
    var other = rest(props, ['variant', 'size', 'block', 'className', 'children', 'icon', 'iconEnd', 'href', 'type', 'disabled']);
    var cls = cx('oc-btn', 'oc-btn-' + variant, size !== 'md' && 'oc-btn-' + size, props.block && 'oc-btn-block', props.className);
    var iconSize = size === 'sm' ? 16 : 18;
    var kids = [
      props.icon ? h(Icon, { key: 'i', name: props.icon, size: iconSize, strokeWidth: 2 }) : null,
      h(Fragment, { key: 'c' }, props.children),
      props.iconEnd ? h(Icon, { key: 'e', name: props.iconEnd, size: iconSize, strokeWidth: 2 }) : null
    ];
    if (props.href) {
      return h('a', Object.assign({ className: cls, href: props.disabled ? undefined : props.href, 'aria-disabled': props.disabled ? 'true' : undefined }, other), kids);
    }
    return h('button', Object.assign({ type: props.type || 'button', className: cls, disabled: props.disabled }, other), kids);
  }

  /* Link */
  function Link(props) {
    var other = rest(props, ['chevron', 'external', 'className', 'children']);
    var ext = props.external ? { target: '_blank', rel: 'noopener noreferrer' } : null;
    return h('a', Object.assign({ className: cx('oc-link', props.className) }, other, ext),
      props.children,
      props.chevron ? h(Icon, { name: 'chevron-right', strokeWidth: 2.25 }) : null,
      props.external ? h(Icon, { name: 'arrow-up-right', strokeWidth: 2.25 }) : null,
      props.external ? h('span', { className: 'oc-sr-only' }, ' (opens in a new tab)') : null);
  }

  /* Badge */
  function Badge(props) {
    var tone = props.tone || 'neutral';
    return h('span', { className: cx('oc-badge', 'oc-badge-' + tone, props.variant === 'text' && 'oc-badge-text', props.className) },
      props.icon ? h(Icon, { name: props.icon, size: 12, strokeWidth: 2.5 }) : null,
      props.children);
  }

  /* NavBar */
  function NavBar(props) {
    var links = props.links || [];
    var actions = props.actions || [];
    var st = React.useState(false);
    var open = st[0];
    var setOpen = st[1];
    var panelId = useId();
    return h('header', { className: cx('oc-nav', props.className), 'data-theme': props.theme },
      h('nav', { className: 'oc-nav-inner', 'aria-label': props.label || 'Global' },
        props.brand ? h('a', { className: 'oc-nav-brand', href: props.brandHref || '#' }, props.brand) : null,
        h('ul', { className: 'oc-nav-links' }, links.map(function (l, i) {
          return h('li', { key: i }, h('a', { className: 'oc-nav-link', href: l.href || '#', 'aria-current': l.current ? 'page' : undefined }, l.label));
        })),
        h('div', { className: 'oc-nav-actions' },
          actions.map(function (a, i) {
            var p = { key: i, className: 'oc-nav-icon', 'aria-label': a.label, title: a.label };
            var icon = h(Icon, { name: a.icon, size: 17 });
            return a.href ? h('a', Object.assign(p, { href: a.href }), icon) : h('button', Object.assign(p, { type: 'button', onClick: a.onClick }), icon);
          }),
          links.length ? h('button', {
            type: 'button', className: 'oc-nav-icon oc-nav-menu', 'aria-label': open ? 'Close menu' : 'Menu',
            'aria-expanded': open, 'aria-controls': panelId, onClick: function () { setOpen(!open); }
          }, h(Icon, { name: open ? 'close' : 'menu', size: 17 })) : null)),
      links.length ? h('div', { id: panelId, className: 'oc-nav-panel', hidden: !open },
        h('ul', null, links.map(function (l, i) {
          return h('li', { key: i }, h('a', { href: l.href || '#', 'aria-current': l.current ? 'page' : undefined }, l.label));
        }))) : null);
  }

  /* Tabs */
  function Tabs(props) {
    var items = props.items || [];
    var c = useControlled(props.value, props.defaultValue !== undefined ? props.defaultValue : (items[0] && items[0].id), props.onChange);
    var value = c[0];
    var setValue = c[1];
    var base = useId();
    var refs = React.useRef([]);
    var activeIndex = Math.max(0, items.findIndex(function (t) { return t.id === value; }));
    function onKey(e) {
      var next = null;
      if (e.key === 'ArrowRight') { next = (activeIndex + 1) % items.length; }
      else if (e.key === 'ArrowLeft') { next = (activeIndex - 1 + items.length) % items.length; }
      else if (e.key === 'Home') { next = 0; }
      else if (e.key === 'End') { next = items.length - 1; }
      if (next !== null) {
        e.preventDefault();
        setValue(items[next].id);
        if (refs.current[next]) { refs.current[next].focus(); }
      }
    }
    var active = items[activeIndex];
    return h('div', { className: cx('oc-tabs', props.align === 'start' && 'oc-tabs-start', props.className) },
      h('div', { role: 'tablist', className: 'oc-tablist', 'aria-label': props.label, onKeyDown: onKey },
        items.map(function (t, i) {
          var sel = i === activeIndex;
          return h('button', {
            key: t.id, ref: function (el) { refs.current[i] = el; }, type: 'button', role: 'tab',
            id: base + '-tab-' + i, 'aria-selected': sel, 'aria-controls': base + '-panel',
            tabIndex: sel ? 0 : -1, className: 'oc-tab', onClick: function () { setValue(t.id); }
          }, t.label);
        })),
      active && active.content !== undefined ? h('div', {
        role: 'tabpanel', id: base + '-panel', 'aria-labelledby': base + '-tab-' + activeIndex, tabIndex: 0, className: 'oc-tabpanel'
      }, active.content) : null);
  }

  /* SegmentedControl */
  function SegmentedControl(props) {
    var options = toOptions(props.options);
    var c = useControlled(props.value, props.defaultValue !== undefined ? props.defaultValue : (options[0] && options[0].value), props.onChange);
    return h('div', { role: 'group', 'aria-label': props.label, className: cx('oc-seg', props.size === 'md' && 'oc-seg-md', props.block && 'oc-seg-block', props.className) },
      options.map(function (o) {
        var on = o.value === c[0];
        return h('button', { key: o.value, type: 'button', className: 'oc-seg-item', 'aria-pressed': on, onClick: function () { c[1](o.value); } }, o.label);
      }));
  }

  /* Hero */
  function Hero(props) {
    var titleId = useId();
    var Tag = props.as || 'h1';
    return h('section', {
      className: cx('oc-hero', props.ground === 'alt' && 'oc-hero-alt', props.align === 'start' && 'oc-hero-start', props.className),
      'data-theme': props.theme, 'aria-labelledby': titleId
    },
      h('div', { className: 'oc-hero-inner' },
        props.eyebrow ? h('p', { className: cx('oc-hero-eyebrow', props.eyebrowTone === 'new' && 'oc-hero-eyebrow-new') }, props.eyebrow) : null,
        h(Tag, { className: 'oc-hero-title', id: titleId }, props.title),
        props.intro ? h('p', { className: 'oc-hero-intro' }, props.intro) : null,
        props.actions ? h('div', { className: 'oc-hero-actions' }, props.actions) : null),
      props.media ? h('div', { className: 'oc-hero-media' }, props.media) : null);
  }

  /* Card */
  function Card(props) {
    var variant = props.variant || 'raised';
    var Tag = props.titleAs || 'h3';
    var mediaPos = props.mediaPosition || (variant === 'tile' ? 'bottom' : 'top');
    var media = props.media ? h('div', { className: 'oc-card-media' }, props.media) : null;
    var title = props.href ? h('a', { className: 'oc-card-link', href: props.href }, props.title) : props.title;
    return h('article', {
      className: cx('oc-card', 'oc-card-' + variant, props.href && 'oc-card-interactive', props.span === 2 && 'oc-span-2', props.className),
      'data-theme': props.theme, style: props.style
    },
      mediaPos === 'top' ? media : null,
      h('div', { className: 'oc-card-body' },
        props.eyebrow ? h('p', { className: cx('oc-card-eyebrow', props.eyebrowTone === 'new' && 'oc-card-eyebrow-new') }, props.eyebrow) : null,
        h(Tag, { className: 'oc-card-title' }, title),
        props.children ? h('div', { className: 'oc-card-text' }, props.children) : null,
        props.actions ? h('div', { className: 'oc-card-actions' }, props.actions) : null),
      mediaPos === 'bottom' ? media : null);
  }

  /* TilesGrid */
  function TilesGrid(props) {
    return h('div', { className: cx('oc-tiles', 'oc-tiles-' + (props.columns || 2), props.className) }, props.children);
  }

  /* ComparisonTable */
  function ComparisonTable(props) {
    var columns = props.columns || [];
    var rows = props.rows || [];
    function cell(v) {
      if (v === true) {
        return h(Fragment, null, h(Icon, { name: 'check', size: 20, strokeWidth: 2, className: 'oc-compare-yes' }), h('span', { className: 'oc-sr-only' }, 'Included'));
      }
      if (v === false || v === null || v === undefined) {
        return h(Fragment, null, h(Icon, { name: 'minus', size: 20, strokeWidth: 2, className: 'oc-compare-no' }), h('span', { className: 'oc-sr-only' }, 'Not included'));
      }
      return v;
    }
    return h('div', { className: cx('oc-compare', props.className), role: 'region', 'aria-label': props.caption || 'Comparison', tabIndex: 0 },
      h('table', { className: 'oc-compare-table' },
        props.caption ? h('caption', { className: 'oc-sr-only' }, props.caption) : null,
        h('thead', null, h('tr', null,
          h('th', { scope: 'col' }, h('span', { className: 'oc-sr-only' }, props.featureLabel || 'Feature')),
          columns.map(function (col, i) {
            return h('th', { key: i, scope: 'col' },
              col.badge ? h('span', { className: 'oc-compare-badge' }, col.badge) : null,
              h('span', { className: 'oc-compare-name' }, col.title),
              col.subtitle ? h('span', { className: 'oc-compare-sub' }, col.subtitle) : null);
          }))),
        h('tbody', null, rows.map(function (r, i) {
          if (r.group) {
            return h('tr', { key: i, className: 'oc-compare-group' }, h('th', { scope: 'colgroup', colSpan: columns.length + 1 }, r.group));
          }
          return h('tr', { key: i }, h('th', { scope: 'row' }, r.label), (r.values || []).map(function (v, j) { return h('td', { key: j }, cell(v)); }));
        }))));
  }

  /* TextField */
  function fieldMessage(id, props) {
    if (props.error) {
      return h('p', { id: id, className: 'oc-field-msg oc-field-error' }, h(Icon, { name: 'alert', size: 16, strokeWidth: 2 }), h('span', null, props.error));
    }
    if (props.hint) { return h('p', { id: id, className: 'oc-field-msg' }, props.hint); }
    return null;
  }
  function TextField(props) {
    var autoId = useId();
    var id = props.id || autoId;
    var msgId = id + '-msg';
    var other = rest(props, ['label', 'hint', 'error', 'className', 'id', 'type', 'placeholder']);
    return h('div', { className: cx('oc-field', props.error && 'oc-field-invalid', props.className) },
      h('div', { className: 'oc-field-control' },
        h('input', Object.assign({
          id: id, type: props.type || 'text', className: 'oc-field-input', placeholder: ' ',
          'aria-invalid': props.error ? 'true' : undefined, 'aria-describedby': (props.error || props.hint) ? msgId : undefined
        }, other)),
        h('label', { htmlFor: id, className: 'oc-field-label' }, props.label)),
      fieldMessage(msgId, props));
  }

  /* Select */
  function Select(props) {
    var autoId = useId();
    var id = props.id || autoId;
    var msgId = id + '-msg';
    var options = toOptions(props.options);
    var other = rest(props, ['label', 'hint', 'error', 'className', 'id', 'options', 'placeholder', 'children']);
    if (props.placeholder && props.value === undefined && props.defaultValue === undefined) { other.defaultValue = ''; }
    return h('div', { className: cx('oc-field', props.error && 'oc-field-invalid', props.className) },
      h('div', { className: 'oc-field-control' },
        h('select', Object.assign({
          id: id, className: 'oc-field-input oc-select-input',
          'aria-invalid': props.error ? 'true' : undefined, 'aria-describedby': (props.error || props.hint) ? msgId : undefined
        }, other),
          props.placeholder ? h('option', { value: '', disabled: true }, props.placeholder) : null,
          options.map(function (o) { return h('option', { key: o.value, value: o.value, disabled: o.disabled }, o.label); }),
          props.children),
        h('label', { htmlFor: id, className: 'oc-field-label oc-field-label-up' }, props.label),
        h(Icon, { name: 'chevron-down', size: 16, strokeWidth: 2, className: 'oc-select-chevron' })),
      fieldMessage(msgId, props));
  }

  /* Checkbox */
  function Checkbox(props) {
    var other = rest(props, ['label', 'description', 'className']);
    return h('label', { className: cx('oc-check', props.className) },
      h('input', Object.assign({ type: 'checkbox', className: 'oc-check-input' }, other)),
      h('span', { className: 'oc-check-box', 'aria-hidden': 'true' }, h(Icon, { name: 'check', size: 16, strokeWidth: 2.5 })),
      h('span', { className: 'oc-check-text' },
        h('span', null, props.label),
        props.description ? h('span', { className: 'oc-check-desc' }, props.description) : null));
  }

  /* Switch */
  function Switch(props) {
    var other = rest(props, ['label', 'description', 'className']);
    return h('label', { className: cx('oc-switch', props.className) },
      h('span', { className: 'oc-switch-text' },
        h('span', null, props.label),
        props.description ? h('span', { className: 'oc-check-desc' }, props.description) : null),
      h('input', Object.assign({ type: 'checkbox', role: 'switch', className: 'oc-switch-input' }, other)),
      h('span', { className: 'oc-switch-track', 'aria-hidden': 'true' }, h('span', { className: 'oc-switch-thumb' })));
  }

  /* Modal */
  function Modal(props) {
    var titleId = useId();
    var ref = React.useRef(null);
    React.useEffect(function () {
      if (props.open && ref.current) { ref.current.focus({ preventScroll: true }); }
    }, [props.open]);
    if (!props.open) { return null; }
    function close() { if (props.onClose) { props.onClose(); } }
    return h('div', {
      className: 'oc-modal-scrim',
      onMouseDown: function (e) { if (e.target === e.currentTarget && props.dismissible !== false) { close(); } }
    },
      h('div', {
        ref: ref, role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': titleId, tabIndex: -1,
        className: cx('oc-modal', props.size && props.size !== 'md' && 'oc-modal-' + props.size, props.className),
        onKeyDown: function (e) { if (e.key === 'Escape') { e.stopPropagation(); close(); } }
      },
        props.onClose ? h('button', { type: 'button', className: 'oc-modal-close', 'aria-label': 'Close', onClick: close }, h(Icon, { name: 'close', size: 16, strokeWidth: 2.25 })) : null,
        h('h2', { id: titleId, className: 'oc-modal-title' }, props.title),
        props.children ? h('div', { className: 'oc-modal-body' }, props.children) : null,
        props.actions ? h('div', { className: 'oc-modal-actions' }, props.actions) : null));
  }

  /* Toast */
  var TOAST_ICON = { info: 'info', success: 'check', warning: 'alert', danger: 'alert' };
  function Toast(props) {
    var tone = props.tone || 'info';
    return h('div', { className: cx('oc-toast', 'oc-toast-' + tone, props.className), role: tone === 'danger' ? 'alert' : 'status' },
      h('span', { className: 'oc-toast-icon', 'aria-hidden': 'true' }, h(Icon, { name: props.icon || TOAST_ICON[tone] || 'info', size: 16, strokeWidth: 2.25 })),
      h('div', { className: 'oc-toast-content' },
        h('p', { className: 'oc-toast-title' }, props.title),
        props.message ? h('p', { className: 'oc-toast-msg' }, props.message) : null),
      props.actionLabel ? h('button', { type: 'button', className: 'oc-toast-action', onClick: props.onAction }, props.actionLabel) : null,
      props.onClose ? h('button', { type: 'button', className: 'oc-toast-close', 'aria-label': 'Dismiss', onClick: props.onClose }, h(Icon, { name: 'close', size: 14, strokeWidth: 2.25 })) : null);
  }

  /* Footer */
  function Footer(props) {
    var columns = props.columns || [];
    var legalLinks = props.legalLinks || [];
    return h('footer', { className: cx('oc-footer', props.className), 'data-theme': props.theme },
      h('div', { className: 'oc-footer-inner' },
        props.note ? h('div', { className: 'oc-footer-note' }, props.note) : null,
        columns.length ? h('nav', { className: 'oc-footer-cols', 'aria-label': 'Footer' }, columns.map(function (col, i) {
          return h('div', { key: i, className: 'oc-footer-col' },
            h('h3', { className: 'oc-footer-heading' }, col.title),
            h('ul', null, (col.links || []).map(function (l, j) {
              return h('li', { key: j }, h('a', { className: 'oc-footer-link', href: l.href || '#' }, l.label));
            })));
        })) : null,
        h('div', { className: 'oc-footer-legal' },
          props.legal ? h('span', null, props.legal) : null,
          legalLinks.length ? h('ul', null, legalLinks.map(function (l, j) {
            return h('li', { key: j }, h('a', { className: 'oc-footer-link', href: l.href || '#' }, l.label));
          })) : null)));
  }

  var api = {
    Button: Button, Link: Link, Icon: Icon, Badge: Badge, NavBar: NavBar, Tabs: Tabs,
    SegmentedControl: SegmentedControl, Hero: Hero, Card: Card, TilesGrid: TilesGrid,
    ComparisonTable: ComparisonTable, TextField: TextField, Select: Select, Checkbox: Checkbox,
    Switch: Switch, Modal: Modal, Toast: Toast, Footer: Footer
  };
  window.Orchard = Object.assign(window.Orchard || {}, api);
})();
