"""Task 2: the template rendering engine and the Template domain object. Pure Python: no network, no database."""

import os
import re
import time

import pytest

from backend.domain import template_engine
from backend.domain.template import Template
from backend.domain.template_engine import (
    MAX_TEMPLATE_CHARS,
    MAX_VALUE_CHARS,
    TemplateSyntaxError,
    check_syntax,
    extract_variables,
    render,
)
from backend.domain.template_variable import VariableSpec
from services.email_template_service import EmailTemplateService

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, 'templates', 'examples')


# ---- detecting variables --------------------------------------------------------------------------------------------
def test_variables_are_found_once_in_order_of_first_appearance():
    assert extract_variables('Hi {{first_name}}, {{company}} / {{ role }} / {{first_name}}') == [
        'first_name',
        'company',
        'role',
    ]


def test_variables_are_found_across_several_texts():
    assert extract_variables('Re {{role}}', 'Hi {{name}} about {{role}}', '{{sender}}') == ['role', 'name', 'sender']


@pytest.mark.parametrize(
    'text',
    [
        'no placeholders',
        '{name}',
        '${name}',
        '{ {name} }',
        '{{ 1abc }}',
        '{{a b}}',
        '{{a.b}}',
        '{{név}}',
        '{{a-b}}',
        '',
    ],
)
def test_things_that_are_not_placeholders_are_not_detected(text):
    assert extract_variables(text) == []


def test_names_may_use_letters_digits_and_underscores():
    assert extract_variables('{{Key_Skill_1}} {{_x}} {{a1_B2}}') == ['Key_Skill_1', '_x', 'a1_B2']


# ---- syntax checking ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    'text', ['Hello {{name}}', 'Hello {{ name }}', 'single { braces } are fine', '', 'a {{x}} b {{y}}']
)
def test_valid_templates_have_no_issues(text):
    assert check_syntax(text) == []


@pytest.mark.parametrize(
    'text',
    [
        '{{}}',
        '{{   }}',
        '{{a b}}',
        '{{a.b}}',
        '{{a|upper}}',
        "{{ __import__('os').system('x') }}",
        '{{ 7*7 }}',
        '{{a}',
        '{a}}',
        '{{a',
        'a}}',
        '{{ {{a}} }}',
        '{{a}}}}',
        '{{név}}',
        '{{1x}}',
        '{% if x %}{{a}}{% endif %}{{',
    ],
)
def test_malformed_placeholders_are_reported(text):
    assert check_syntax(text), text


def test_issue_positions_point_at_the_problem():
    issues = check_syntax('Hello {{a b}} and {{ok}} and {{')
    assert [(i.position) for i in issues] == [6, 29]


def test_rendering_a_malformed_template_raises_instead_of_guessing():
    with pytest.raises(TemplateSyntaxError) as err:
        render('Hello {{ 7*7 }}', {})
    assert err.value.issues and 'not a valid variable name' in str(err.value)


# ---- replacing variables --------------------------------------------------------------------------------------------
def test_values_are_inserted_and_trimmed():
    out = render('Hi {{first_name}} from {{ company }}, {{first_name}}!', {'first_name': '  Ada ', 'company': 'Acme'})
    assert (out.ok, out.text) == (True, 'Hi Ada from Acme, Ada!')


def test_extra_values_are_ignored():
    assert render('Hi {{a}}', {'a': 'x', 'unused': 'y'}).text == 'Hi x'


def test_numbers_and_booleans_become_text():
    assert render('{{n}} {{z}} {{b}} {{f}}', {'n': 42, 'z': 0, 'b': True, 'f': 1.5}).text == '42 0 True 1.5'


# ---- missing, blank, null -------------------------------------------------------------------------------------------
@pytest.mark.parametrize('empty', [None, '', '   ', '\t\n', float('nan')])
def test_missing_and_blank_values_count_as_missing(empty):
    out = render('Hi {{name}}', {'name': empty})
    assert (out.ok, out.text, out.missing) == (False, None, ('name',))


def test_an_absent_key_is_missing_and_all_missing_names_are_listed_once():
    out = render('{{a}} {{b}} {{a}}', {})
    assert out.missing == ('a', 'b')


def test_zero_is_a_real_value_not_a_missing_one():
    assert render('{{n}}', {'n': 0}).ok


# ---- optional variables and defaults ------------------------------------------------------------------------------
def test_an_optional_variable_without_a_default_becomes_empty():
    out = render('Hi{{title}}.', {}, {'title': VariableSpec('title', required=False)})
    assert (out.ok, out.text) == (True, 'Hi.')


def test_a_default_fills_a_missing_value_and_is_reported():
    out = render('Hi {{name}}', {'name': ' '}, {'name': VariableSpec('name', required=False, default='there')})
    assert (out.text, out.used_defaults) == ('Hi there', ('name',))


def test_a_default_also_satisfies_a_required_variable():
    assert (
        render('Hi {{name}}', {}, {'name': VariableSpec('name', required=True, default='friend')}).text == 'Hi friend'
    )


def test_a_default_is_not_used_when_a_value_exists():
    out = render('Hi {{name}}', {'name': 'Ada'}, {'name': VariableSpec('name', default='friend')})
    assert (out.text, out.used_defaults) == ('Hi Ada', ())


def test_variable_spec_validates_its_own_name_and_default():
    assert VariableSpec('ok_1').problems() == []
    assert VariableSpec('1bad').problems() and VariableSpec('has space').problems()
    assert VariableSpec('x' * 129).problems() and not VariableSpec('x' * 128).problems()
    assert VariableSpec('x', default=5).problems()


# ---- no code execution, no re-expansion ------------------------------------------------------------------------------
def test_a_value_that_looks_like_a_placeholder_is_refused_and_never_expanded():
    out = render('Hi {{a}} {{b}}', {'a': '{{b}}', 'b': 'SECRET'})
    assert (out.ok, out.text, out.invalid) == (False, None, ('a',))


def test_a_value_with_a_lone_brace_is_just_text():
    assert render('x {{a}}', {'a': '{{'}).text == 'x {{'


def test_python_format_syntax_in_a_template_is_plain_text():
    text = 'Hello {0.__class__} and {name!r} and %(name)s {{n}}'
    assert render(text, {'n': 'ok'}).text == 'Hello {0.__class__} and {name!r} and %(name)s ok'


def test_dunder_names_are_just_variable_names_looked_up_in_the_values():
    out = render('{{__class__}}', {'name': 'x'})
    assert out.missing == ('__class__',)
    assert render('{{__class__}}', {'__class__': 'value'}).text == 'value'


def test_the_engine_source_never_evaluates_or_formats_text():
    source = open(template_engine.__file__, encoding='utf-8').read()
    # a call to the builtin, not a method such as re.compile(...)
    assert not re.search(r'(?<![\w.])(eval|exec|compile|__import__|getattr|setattr|globals|locals)\(', source)
    assert '.format(' not in source and 'string.Template' not in source and 'import jinja2' not in source


# ---- HTML ------------------------------------------------------------------------------------------------------------
def test_html_bodies_escape_values_but_keep_the_authors_markup():
    out = render('<p>Hi <b>{{name}}</b></p>', {'name': '<script>alert("x")</script> & \'q\''}, html_format=True)
    assert out.text == '<p>Hi <b>&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; &#x27;q&#x27;</b></p>'


def test_text_bodies_are_not_escaped():
    assert render('Hi {{name}}', {'name': '<b> & "'}).text == 'Hi <b> & "'


def test_defaults_are_escaped_in_html_too():
    out = render('{{x}}', {}, {'x': VariableSpec('x', default='<i>')}, html_format=True)
    assert out.text == '&lt;i&gt;'


# ---- headers (the subject line) --------------------------------------------------------------------------------------
@pytest.mark.parametrize('bad', ['Ada\nBcc: evil@example.com', 'Ada\r\nBcc: x', 'a\rb'])
def test_a_line_break_in_a_subject_value_is_refused(bad):
    out = render('Hello {{name}}', {'name': bad}, header=True)
    assert (out.ok, out.invalid) == (False, ('name',))


def test_a_line_break_is_allowed_in_a_body_value():
    assert render('{{note}}', {'note': 'line1\nline2'}).text == 'line1\nline2'


def test_a_default_with_a_line_break_is_refused_in_a_subject():
    out = render('{{x}}', {}, {'x': VariableSpec('x', default='a\nb')}, header=True)
    assert out.invalid == ('x',)


# ---- Unicode and awkward characters ----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    'value',
    [
        'José Núñez',
        'Zoë',
        '李雷',
        'مرحبا',
        'Привет',
        'नमस्ते',
        '😀 party 🎉',
        'é (combining)',
        'a​b (zero width)',
        '\U0001f468‍\U0001f469‍\U0001f467',
        'Ünï cødé',
    ],
)
def test_unicode_is_preserved_exactly(value):
    out = render('«{{v}}» — ok · {{v}}', {'v': value})
    assert out.text == f'«{value}» — ok · {value}'


def test_unicode_in_the_template_text_itself_is_preserved():
    assert render('Grüße {{n}} ✓ 你好', {'n': 'x'}).text == 'Grüße x ✓ 你好'


def test_a_nul_character_in_a_value_is_refused():
    assert render('{{v}}', {'v': 'a\x00b'}).invalid == ('v',)


# ---- limits ---------------------------------------------------------------------------------------------------------
def test_oversized_templates_and_values_are_refused():
    with pytest.raises(TemplateSyntaxError):
        render('x' * (MAX_TEMPLATE_CHARS + 1), {})
    assert render('{{v}}', {'v': 'x' * (MAX_VALUE_CHARS + 1)}).invalid == ('v',)


def test_pathological_input_does_not_hang():
    start = time.perf_counter()
    check_syntax('{{' * 90_000)
    check_syntax('{{ ' + 'a' * 150_000)
    check_syntax('{{' + '{' * 150_000)
    assert time.perf_counter() - start < 3


# ---- the Template object -------------------------------------------------------------------------------------------
def make_template(**overrides):
    base = dict(
        name='Intro',
        subject='Application for {{role}} at {{company}}',
        body='Hi {{first_name}},\n\nI came across {{company}} and wanted to ask about {{role}}.\n\nBest regards,\n'
        '{{sender_name}}',
    )
    base.update(overrides)
    return Template(**base)


def test_a_template_detects_its_variables_from_subject_body_and_signature():
    t = make_template(signature='{{sender_phone}}')
    assert t.detected_variables() == ['role', 'company', 'first_name', 'sender_name', 'sender_phone']
    assert set(t.specs()) == set(t.detected_variables()) and all(s.required for s in t.specs().values())


def test_a_valid_template_has_no_problems():
    assert make_template().validate() == []


@pytest.mark.parametrize(
    'overrides, fragment',
    [
        ({'name': ' '}, 'needs a name'),
        ({'subject': ''}, 'subject is empty'),
        ({'body': '\n '}, 'body is empty'),
        ({'content_format': 'markdown'}, 'content format'),
        ({'subject': 'a\nb'}, 'single line'),
        ({'subject': 'Hello {{a b}}'}, 'subject: '),
        ({'body': 'Hi {{'}, 'body: '),
        ({'signature': '{{ 7*7 }}'}, 'signature: '),
        ({'variables': [VariableSpec('nothere')]}, 'not used in the template'),
        ({'variables': [VariableSpec('role'), VariableSpec('role')]}, 'configured twice'),
        ({'variables': [VariableSpec('bad name')]}, 'invalid variable name'),
    ],
)
def test_validation_explains_each_problem(overrides, fragment):
    errors = make_template(**overrides).validate()
    assert any(fragment in e for e in errors), errors


VALUES = {'first_name': 'Ada', 'company': 'Acme', 'role': 'Engineer', 'sender_name': 'Sam'}


def test_rendering_a_template_fills_subject_and_body_separately():
    msg = make_template().render(VALUES)
    assert msg.ok and msg.subject == 'Application for Engineer at Acme'
    assert msg.body == 'Hi Ada,\n\nI came across Acme and wanted to ask about Engineer.\n\nBest regards,\nSam'


def test_missing_variables_from_every_part_are_collected_once():
    t = make_template(signature='{{sender_phone}} {{company}}')
    msg = t.render({'first_name': 'Ada'})
    assert (msg.ok, msg.subject, msg.body) == (False, None, None)
    assert msg.missing == ('role', 'company', 'sender_name', 'sender_phone')


def test_the_signature_is_appended_after_a_blank_line_in_text_and_after_a_newline_in_html():
    assert make_template(signature='-- {{sender_name}}').render(VALUES).body.endswith('Sam\n\n-- Sam')
    html_t = make_template(
        content_format='html', body='<p>Hi {{first_name}}</p>', signature='<i>{{sender_name}}</i>', subject='Hi'
    )
    assert html_t.render(VALUES).body == '<p>Hi Ada</p>\n<i>Sam</i>'


def test_html_templates_escape_values_in_body_and_signature_but_not_in_the_subject():
    t = make_template(
        content_format='html', subject='{{company}} & you', body='<p>{{company}}</p>', signature='<i>{{company}}</i>'
    )
    msg = t.render({'company': 'A&B <x>'})
    assert msg.subject == 'A&B <x> & you'
    assert msg.body == '<p>A&amp;B &lt;x&gt;</p>\n<i>A&amp;B &lt;x&gt;</i>'


def test_defaults_and_optional_variables_come_from_the_templates_settings():
    t = make_template(
        body='Hi {{first_name}}{{suffix}}',
        subject='S',
        variables=[VariableSpec('first_name', default='there'), VariableSpec('suffix', required=False)],
    )
    msg = t.render({})
    assert (msg.ok, msg.body, msg.used_defaults) == (True, 'Hi there', ('first_name',))


def test_a_subject_line_break_makes_the_whole_message_invalid():
    msg = make_template().render({**VALUES, 'company': 'Acme\nBcc: x@example.com'})
    assert (msg.ok, msg.invalid) == (False, ('company',))


def test_rendering_a_malformed_template_raises():
    with pytest.raises(TemplateSyntaxError):
        make_template(body='Hi {{').render(VALUES)


# ---- backward compatibility with the existing renderer ---------------------------------------------------------------
@pytest.mark.parametrize('name', ['founder', 'cold', 'recruiter', 'followup'])
def test_the_new_engine_renders_the_sample_templates_exactly_like_the_legacy_renderer(name):
    legacy = EmailTemplateService(EXAMPLES)
    body, subject = legacy.load_template(name, 'txt'), legacy.load_template(f'{name}_subject', 'txt')
    names = extract_variables(subject, body)
    in_subject = legacy.placeholders(subject)
    assert names == in_subject + [n for n in legacy.placeholders(body) if n not in in_subject]
    values = {n: f' value-{i} ' for i, n in enumerate(names)}
    for text in (subject, body):
        expected, missing = EmailTemplateService.render_strict(text, values)
        assert missing is None
        assert render(text, values).text == expected


def test_both_renderers_refuse_the_same_bad_inputs():
    text = 'Hi {{a}} {{b}}'
    for values in ({'a': 'x'}, {'a': 'x', 'b': '  '}, {'a': '{{b}}', 'b': 'y'}):
        legacy_result, _ = EmailTemplateService.render_strict(text, values)
        assert legacy_result is None and render(text, values).ok is False
