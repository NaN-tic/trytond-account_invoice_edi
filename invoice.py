# -*- coding: utf-8 -*
# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
import os
import glob
import time
from datetime import datetime
from decimal import Decimal
from stdnum import ean
from jinja2 import Template

from trytond.model import fields, ModelSQL, ModelView
from trytond.pool import PoolMeta, Pool
from trytond.pyson import Eval, Not
from trytond.transaction import Transaction
from trytond.exceptions import UserError, UserWarning
from trytond.i18n import gettext
import trytond.config as config_
from trytond.modules.party_edi.party import SUPPLIER_TYPE, SupplierEdiMixin
from .datamanager import FileDataManager

DEFAULT_FILES_LOCATION = '/tmp/invoice'

# Tryton to EDI UOMS mapping
MODULE_PATH = os.path.dirname(os.path.abspath(__file__))
KNOWN_EXTENSIONS = ['.txt', '.edi', '.pla']
DATE_FORMAT = '%Y%m%d'

retry = config_.getint('edi', 'retry', default=5)
ALDI_ORDERS_DOCUMENT_TYPE = 'ORDERS_D_01B_UN_EAN010'


def to_date(value):
    if value is None or value == '':
        return None
    return datetime.strptime(value, DATE_FORMAT).date()


def to_decimal(value, digits=2):
    if value is None or value == '':
        return None
    return Decimal(value).quantize(Decimal('10')**-digits)


class SupplierEdi(SupplierEdiMixin, ModelSQL, ModelView):
    'Supplier Edi'
    __name__ = 'invoice.edi.supplier'

    edi_invoice = fields.Many2One('invoice.edi', 'Edi Invoice')

    def read_NADSCO(self, message):
        self.type_ = 'NADSCO'
        self.edi_code = message.pop(0) if message else ''
        self.name = message.pop(0) if message else ''
        if message:
            self.commercial_register = message.pop(0)
        if message:
            self.street = message.pop(0)
        if message:
            self.city = message.pop(0)
        if message:
            self.zip = message.pop(0)
        if message:
            self.vat = message.pop(0)

    def read_NADBCO(self, message):
        self.type_ = 'NADBCO'
        self.edi_code = message.pop(0) if message else ''
        self.name = message.pop(0) if message else ''
        if message:
            self.street = message.pop(0)
        if message:
            self.city = message.pop(0)
        if message:
            self.zip = message.pop(0)
        if message:
            self.vat = message.pop(0)

    def read_NADSU(self, message):
        self.type_ = 'NADSU'
        self.edi_code = message.pop(0) if message else ''
        self.name = message.pop(0) if message else ''
        if message:
            self.commercial_register = message.pop(0)
        if message:
            self.street = message.pop(0)
        if message:
            self.city = message.pop(0)
        if message:
            self.zip = message.pop(0)
        if message:
            self.vat = message.pop(0)

    def read_NADBY(self, message):
        self.type_ = 'NADBY'
        self.edi_code = message.pop(0) if message else ''
        self.name = message.pop(0) if message else ''
        if message:
            self.street = message.pop(0)
        if message:
            self.city = message.pop(0)
        if message:
            self.zip = message.pop(0)
        if message:
            self.vat = message.pop(0)
        if message:
            self.section = message.pop(0)

    def read_NADII(self, message):
        self.type_ = 'NADII'
        self.edi_code = message.pop(0) if message else ''
        self.name = message.pop(0) if message else ''
        if message:
            self.street = message.pop(0)
        if message:
            self.city = message.pop(0)
        if message:
            self.zip = message.pop(0)
        if message:
            self.vat = message.pop(0)
        if message:
            self.country_code = message.pop(0)

    def read_NADIV(self, message):
        self.type_ = 'NADIV'
        self.edi_code = message.pop(0) if message else ''
        self.name = message.pop(0) if message else ''
        if message:
            self.street = message.pop(0)
        if message:
            self.city = message.pop(0)
        if message:
            self.zip = message.pop(0)
        if message:
            self.vat = message.pop(0)
        if message:
            self.section = message.pop(0)

    def read_NADMS(self, message):
        self.type_ = 'NADMS'
        self.edi_code = message.pop(0) if message else ''

    def read_NADDP(self, message):
        self.type_ = 'NADDP'
        self.edi_code = message.pop(0) if message else ''
        self.name = message.pop(0) if message else ''
        if message:
            self.street = message.pop(0)
        if message:
            self.city = message.pop(0)
        if message:
            self.zip = message.pop(0)

    def read_NADPE(self, message):
        self.type_ = 'NADPE'
        self.edi_code = message.pop(0) if message else ''

    def read_NADDL(self, message):
        self.type_ = 'NADDL'
        self.edi_code = message.pop(0) if message else ''
        self.name = message.pop(0) if message else ''
        if message:
            self.street = message.pop(0)
        if message:
            self.city = message.pop(0)
        if message:
            self.zip = message.pop(0)
        if message:
            self.vat = message.pop(0)

    def read_NAD(self, message):
        self.type_ = 'NAD'
        self.edi_code = message.pop(0) if message else ''
        if message:
            self.vat = message.pop(0)


class InvoiceEdiReference(ModelSQL, ModelView):
    'Account Invoice Reference'
    __name__ = 'invoice.edi.reference'

    type_ = fields.Selection([
            ('DQ', 'Shipment'),
            ('ON', 'Purchase'),
            ('CT', 'Contract'),
            ('IV', 'Invoice'),
            ('AAK', 'Expedition'),
            ('ALO', 'Confirmed Reception'),
            ('move', 'Move'),
            ('LI', 'Line Number'),
            ('SNR', 'Medical Record'),
            ('PDR', 'Identicket number'),
            ('AIJ', 'Charge note to be credited'),
            ('RFA', 'Invoice number related'),
            ], 'Reference Code')

    value = fields.Char('Reference')
    line_number = fields.Char('Line Number')
    origin = fields.Reference('Reference', selection='get_resource')
    edi_invoice = fields.Many2One('invoice.edi', 'Edi Invoice',
        ondelete='CASCADE')
    edi_invoice_line = fields.Many2One('invoice.edi.line',
        'Edi Invoice Line', ondelete='CASCADE')

    @classmethod
    def get_resource(cls):
        'Return list of Model names for resource Reference'
        return [(None, ''), ('stock.shipment.in', 'Shipment'),
            ('purchase.purchase', 'Purchase'), ('account.invoice', 'Invoice'),
            ('stock.move', 'Move')]

    def read_message(self, message):
        if message:
            message.pop(0)
        type_ = message.pop(0) if message else ''
        value = message.pop(0) if message else ''
        self.type_ = type_
        self.value = value

    def search_reference(self):
        model = None
        if self.type_ == 'DQ':
            model = 'stock.shipment.in'
        elif self.type_ == 'ON':
            model = 'purchase.purchase'
        elif self.type_ == 'IV':
            model = 'account.invoice'
        if self.type_ == 'move':
            model = 'stock.move'

        if not model:
            return

        Model = Pool().get(model)
        res = Model.search([('number', '=', self.value)], limit=1)
        self.origin = None
        if res != []:
            self.origin = res[0]

    def get_rec_name(self, name):
        parts = []
        if self.value:
            parts.append(self.value)
        if self.type_:
            field = type(self).type_
            parts.append(field.translated().__get__(self, type(self)))
        return ' — '.join(parts) or super().get_rec_name(name)

    @classmethod
    def search_rec_name(cls, name, clause):
        return [('value', *clause[1:])]


class InvoiceEdiMaturityDates(ModelSQL, ModelView):
    'Edi Maturity Dates'
    __name__ = 'invoice.edi.maturity_date'

    type_ = fields.Selection([('35', 'Unique Payment'),
        ('21', 'Various Payments')], 'Type')
    maturity_date = fields.Date('Maturity Date')
    amount = fields.Numeric('Amount', digits=(16, 2))
    invoice_edi = fields.Many2One('invoice.edi', 'Edi Invoice',
        ondelete='CASCADE')

    def get_rec_name(self, name):
        parts = []
        if self.maturity_date is not None:
            parts.append(str(self.maturity_date))
        if self.amount is not None:
            parts.append(str(self.amount))
        return ' — '.join(parts) or super().get_rec_name(name)


class InvoiceEdiDiscount(ModelSQL, ModelView):
    'Edi discount'
    __name__ = 'invoice.edi.discount'

    type_ = fields.Selection([('A', 'Discount'), ('C', 'Charge')], 'Type')
    sequence = fields.Integer('sequence')
    discount = fields.Selection([(None, ''), ('EAB', 'Prompt Payment'),
        ('ABH', 'Volume or Abseling'), ('TD', 'Commercial'), ('FC', 'Freight'),
        ('PC', 'Packaging'), ('SH', 'Mounting'), ('IN', 'INSURANCE'),
        ('CW', 'Container'), ('RAD', 'Charge Container'), ('FI', 'Finance'),
        ('VEJ', 'Grren Dot'), ('X40', 'Royal decree')], 'Discount Type')
    percent = fields.Numeric('Percent', digits=(16, 2))
    amount = fields.Numeric('Amount', digits=(16, 2))
    invoice_edi = fields.Many2One('invoice.edi', 'Edi Invoice',
        ondelete='CASCADE')
    invoice_edi_line = fields.Many2One('invoice.edi.line',
        'Edi Invoice Line', ondelete='CASCADE')

    def get_rec_name(self, name):
        parts = []
        if self.amount is not None:
            parts.append(str(self.amount))
        if self.type_:
            field = type(self).type_
            parts.append(field.translated().__get__(self, type(self)))
        return ' — '.join(parts) or super().get_rec_name(name)


class InvoiceEdi(ModelSQL, ModelView):
    'Account Invoice Edi Reception Header'
    __name__ = 'invoice.edi'

    company = fields.Many2One('company.company', 'Company', readonly=True)
    number = fields.Char('Number', readonly=True)
    invoice = fields.Many2One('account.invoice', 'Invoice')
    type_ = fields.Selection([
            ('380', 'Invoice'),
            ('381', 'Credit'),
            ('383', 'Charge Note')],
        'Document Type', readonly=True)
    function_ = fields.Selection([
            (None, ''),
            ('9', 'Original'),
            ('31', 'Copy')],
        'Message Function', readonly=True)
    invoice_date = fields.Date('Invoice Date', readonly=True)
    service_date = fields.Date('Service Date', readonly=True)
    start_period_date = fields.Date('Start Period', readonly=True)
    end_period_date = fields.Date('End Period', readonly=True)
    payment_type_value = fields.Selection([
            (None, ''),
            ('42', 'Account Bank'),
            ('10', 'cash'),
            ('20', 'check'),
            ('60', 'Bank Note'),
            ('14E', 'Bank Draft'),
            ('30', 'Credit Transfer')],
        'Payment Type Value', readonly=True)
    payment_type = fields.Many2One('account.payment.type', 'Payment Type',
        readonly=True)
    factoring = fields.Boolean('Factoring', readonly=True)
    currency_code = fields.Char('Currency Code', readonly=True)
    currency = fields.Many2One('currency.currency', 'Currency', readonly=True)
    maturity_dates = fields.One2Many('invoice.edi.maturity_date',
        'invoice_edi', 'Maturity Dates', readonly=True)
    discounts = fields.One2Many('invoice.edi.discount',
            'invoice_edi', 'Discounts', readonly=True)
    net_amount = fields.Numeric('Net Amount', digits=(16, 2), readonly=True)
    gross_amount = fields.Numeric('Gross Amount', digits=(16, 2),
        readonly=True)
    base_amount = fields.Numeric('Base Amount', digits=(16, 2), readonly=True)
    total_amount = fields.Numeric('Total Amount', digits=(16, 2),
        readonly=True)
    tax_amount = fields.Numeric('Tax Amount', digits=(16, 2), readonly=True)
    discount_amount = fields.Numeric('Discount Amount', digits=(16, 2),
        readonly=True)
    charge_amount = fields.Numeric('Charge Amount', digits=(16, 2),
        readonly=True)
    taxes = fields.One2Many('invoice.edi.tax', 'edi_invoice', 'Taxes',
        readonly=True)
    lines = fields.One2Many('invoice.edi.line', 'edi_invoice', 'Lines')
    suppliers = fields.One2Many('invoice.edi.supplier', 'edi_invoice',
        'Supplier', readonly=True)
    references = fields.One2Many('invoice.edi.reference',
        'edi_invoice', 'References', readonly=True)
    state = fields.Function(fields.Selection([('draft', 'Draft'),
        ('confirmed', 'Confirmed')], 'State'), 'get_state',
        searcher='search_state')
    differences_state = fields.Function(fields.Selection([
        (None, ''), ('ok', 'Ok'), ('difference', 'Difference')],
        'Difference State'), 'get_differences_state')
    difference_amount = fields.Function(fields.Numeric('Differences',
        digits=(16, 2)), 'get_difference_amount')
    party = fields.Function(fields.Many2One('party.party', 'Invoice Party',
        context={
            'company': Eval('company', -1),
            }, depends=['company']),
        'get_party', searcher='search_party')
    manual_party = fields.Many2One('party.party', 'Manual Party', context={
            'company': Eval('company', -1),
            }, depends=['company'])
    comment = fields.Text('Comment')

    @classmethod
    def __setup__(cls):
        super(InvoiceEdi, cls).__setup__()
        cls._order = [
            ('invoice_date', 'DESC'),
            ('id', 'DESC'),
            ]
        cls._buttons.update({
            'create_invoices': {},
            'search_references': {}
        })

    @staticmethod
    def default_state():
        return 'draft'

    @staticmethod
    def default_company():
        return Transaction().context.get('company')

    def get_state(self, name):
        if self.invoice:
            return 'confirmed'
        return 'draft'

    @classmethod
    def search_state(cls, name, clause):
        if clause[-1] == 'draft':
            return [('invoice', clause[1], None)]
        return [('invoice', '!=', None)]

    def get_differences_state(self, name):
        if not self.invoice:
            return
        if self.invoice.total_amount != self.total_amount:
            return 'difference'
        return 'ok'

    def get_difference_amount(self, name):
        if not self.invoice:
            return
        return self.total_amount - self.invoice.total_amount

    @classmethod
    def search_party(cls, name, clause):
        return ['OR', ('manual_party', ) + tuple(clause[1:]),
                [('suppliers.type_', '=', 'NADSU'),
                    ('suppliers.party', ) + tuple(clause[1:])]]

    def get_party(self, name):
        if self.manual_party:
            return self.manual_party.id
        for s in self.suppliers:
            if s.type_ == 'NADSU':
                return s.party and s.party.id

    def read_INV(self, message):
        self.number = message.pop(0) if message else ''
        self.type_ = message.pop(0) if message else ''
        self.function_ = '9'
        if message:
            self.function_ = message.pop(0)

    def read_TXT(self, message):
        self.comment = message.pop(0) if message else ''

    def read_DTM(self, message):
        self.invoice_date = to_date(message.pop(0)[0:8]) if message else None
        if message:
            self.service_date = to_date(message.pop(0)[0:8])
        if message:
            period = message.pop(0)
            self.start_period_date = to_date(period[0:8])
            self.end_period_date = to_date(period[8:])

    def read_PAI(self, message):
        payment_type = message.pop(0) if message else ''
        self.payment_type_value = payment_type
        factoring = False
        if message:
            factoring = message.pop(0)

        self.factoring = factoring

    def read_RFF(self, message):
        REF = Pool().get('invoice.edi.reference')
        ref = REF()
        ref.type_ = message.pop(0) if message else ''
        ref.value = message.pop(0) if message else ''
        if message:
            ref.line_number = message.pop(0)
        ref.search_reference()
        if not getattr(self, 'references', False):
            self.references = []
        self.references += (ref,)

    def read_CUX(self, message):
        message.pop(0)
        self.currency_code = message.pop(0) if message else ''

    def read_PAT(self, message):
        MaturityDate = Pool().get('invoice.edi.maturity_date')
        line = MaturityDate()
        line.type_ = message.pop(0) if message else ''
        line.maturity_date = to_date(message.pop(0)) if message else None
        if message:
            line.amount = to_decimal(message.pop(0))
        if not getattr(self, 'maturity_dates', False):
            self.maturity_dates = []
        self.maturity_dates += (line,)

    def read_ALC(self, message):
        Discount = Pool().get('invoice.edi.discount')
        discount = Discount()
        discount.type_ = message.pop(0) if message else ''
        sequence = message.pop(0) if message else ''
        discount.sequence = int(sequence) or None
        discount.discount = message.pop(0) if message else ''
        discount.percent = to_decimal(message.pop(0)
            ) if message else Decimal(0)
        discount.amount = to_decimal(message.pop(0)
            ) if message else Decimal(0)
        if not getattr(self, 'discounts', False):
            self.discounts = []
        self.discounts += (discount,)

    def read_MOARES(self, message):
        self.net_amount = to_decimal(message.pop(0)) if message else Decimal(0)
        self.gross_amount = to_decimal(message.pop(0)
            ) if message else Decimal(0)
        self.base_amount = to_decimal(message.pop(0)
            ) if message else Decimal(0)
        self.total_amount = to_decimal(message.pop(0)
            ) if message else Decimal(0)
        self.tax_amount = to_decimal(message.pop(0)) if message else Decimal(0)
        if message:
            self.discount_amount = to_decimal(message.pop(0))
        if message:
            self.charge_amount = to_decimal(message.pop(0))

    def read_TAXRES(self, message):
        Tax = Pool().get('invoice.edi.tax')
        tax = Tax()
        tax.type_ = message.pop(0)
        tax.percent = to_decimal(message.pop(0)) if message else Decimal(0)
        tax.tax_amount = to_decimal(message.pop(0)) if message else Decimal(0)
        if message:
            tax.base_amount = to_decimal(message.pop(0))
        tax.search_tax()
        if not getattr(self, 'taxes', False):
            self.taxes = []
        self.taxes += (tax,)

    def read_CNTRES(self, message):
        pass

    @classmethod
    def import_edi_file(cls, invoices, data):
        pool = Pool()
        Invoice = pool.get('invoice.edi')
        InvoiceLine = pool.get('invoice.edi.line')
        SupplierEdi = pool.get('invoice.edi.supplier')
        Configuration = pool.get('invoice.edi.configuration')

        config = Configuration(1)
        separator = config.separator

        invoice = None
        invoice_line = None
        document_type = data.pop(0).replace('\n', '').replace('\r', '')
        if document_type != 'INVOIC_D_93A_UN_EAN007':
            return
        for line in data:
            line = line.replace('\n', '').replace('\r', '')
            line = line.split(separator)
            msg_id = line.pop(0)
            if msg_id == 'INV':
                invoice = Invoice()
                invoice.read_INV(line)
            elif msg_id == 'LIN':
                # if invoice_line:
                #     invoice_line.search_related(invoice)
                invoice_line = InvoiceLine()
                invoice_line.read_LIN(line)
                if not getattr(invoice, 'lines', False):
                    invoice.lines = []
                invoice.lines += (invoice_line,)
            elif 'LIN' in msg_id:
                if hasattr(invoice_line, 'read_%s' % msg_id):
                    getattr(invoice_line, 'read_%s' % msg_id)(line)
            elif msg_id in [x[0] for x in SUPPLIER_TYPE]:
                supplier = SupplierEdi()
                if hasattr(supplier, 'read_%s' % msg_id):
                    getattr(supplier, 'read_%s' % msg_id)(line)
                supplier.search_party()
                if not getattr(invoice, 'suppliers', False):
                    invoice.suppliers = []
                invoice.suppliers += (supplier,)
            elif 'NAD' in msg_id:
                continue
            else:
                if hasattr(invoice, 'read_%s' % msg_id):
                    getattr(invoice, 'read_%s' % msg_id)(line)

        # invoice_line.search_related(invoice)
        return invoice

    def add_attachment(self, attachment, filename=None):
        pool = Pool()
        Attachment = pool.get('ir.attachment')
        if not filename:
            filename = datetime.now().strftime("%y/%m/%d %H:%M:%S")
        attach = Attachment(
            name=filename,
            type='data',
            data=attachment.encode('utf8'),
            resource=self)
        attach.save()

    @classmethod
    def import_edi_files(cls, invoices=None):
        pool = Pool()
        Configuration = pool.get('invoice.edi.configuration')
        configuration = Configuration(1)
        source_path = os.path.abspath(configuration.edi_files_path
            or DEFAULT_FILES_LOCATION)
        files = [os.path.join(source_path, fp) for fp in
            os.listdir(source_path) if os.path.isfile(os.path.join(
                    source_path, fp))]
        files_to_delete = []
        to_save = []
        attachments = dict()
        for fname in files:
            if fname[-4:].lower() not in KNOWN_EXTENSIONS:
                continue
            with open(fname, 'r', encoding='latin-1') as fp:
                data = fp.readlines()
                invoice = cls.import_edi_file([], data)

            basename = os.path.basename(fname)
            if invoice:
                attachments[invoice] = ("\n".join(data), basename)
                to_save.append(invoice)
                files_to_delete.append(fname)

        if to_save:
            cls.save(to_save)

        with Transaction().set_user(0, set_context=True):
            for invoice, (data, basename) in attachments.items():
                invoice.add_attachment(data, basename)

        if files_to_delete:
            for file in files_to_delete:
                os.remove(file)

        cls.search_references(to_save)

    def get_invoice(self):
        pool = Pool()
        Invoice = pool.get('account.invoice')

        invoice = Invoice()
        invoice.currency = Invoice.default_currency()
        invoice.company = self.company
        invoice.party = self.party
        invoice.on_change_party()
        invoice.reference = self.number
        invoice.invoice_date = self.invoice_date
        invoice.type = 'in'
        invoice.set_journal()
        invoice._update_account()
        invoice.state = 'draft'
        return invoice

    def get_discount_invoice_line(self, description, amount, taxes=None):
        Config = Pool().get('account.configuration')
        config = Config(1)
        Line = Pool().get('account.invoice.line')
        line = Line()
        line.invoice_type = 'in'
        line.party = self.party
        line.type = 'line'
        line.description = description
        line.quantity = 1
        line.unit_price = amount
        line.account = config.default_product_account_expense
        line.taxes = taxes
        return line

    @classmethod
    @ModelView.button
    def search_references(cls, edi_invoices):
        for edi_invoice in edi_invoices:
            if edi_invoice.invoice:
                continue
            invoice = edi_invoice.get_invoice()
            invoice.lines = []
            for eline in edi_invoice.lines:
                eline.search_related(edi_invoice)
                eline.save()

    @classmethod
    def edi_invoice_attach(cls, edi_invoices):
        pool = Pool()
        Config = pool.get('invoice.edi.configuration')
        Attachment = pool.get('ir.attachment')

        config = Config(1)
        edi_invoice_file_path = config.edi_invoice_file_path
        if not edi_invoice_file_path:
            return
        source_path = os.path.abspath(edi_invoice_file_path)

        transaction = Transaction()

        datamanager = FileDataManager()
        datamanager = transaction.join(datamanager)

        to_save = []
        to_delete = []
        for edi_invoice in edi_invoices:
            invoice = edi_invoice.invoice
            if invoice.type != 'in' or not invoice.reference:
                continue
            reference = invoice.reference

            op_suppliers = [x.edi_code for x in edi_invoice.suppliers]

            # INVOIC_<invoice number>_<PO supplier>_<timestamp>.pdf
            # INVOIC_20220014664_8436562372729_20220527105445.pdf
            _file = None
            for file_name in sorted(glob.glob(os.path.join(source_path, '*'))):
                fname = os.path.basename(file_name).lower()
                if (not fname.startswith('invoic_')
                        or not fname.endswith('pdf')):
                    continue
                fname = fname.split('_')
                if len(fname) < 4:
                    continue
                if fname[1] == reference.lower():
                    if fname[2] in op_suppliers:
                        _file = file_name
                        break

            if not _file:
                continue

            attachment = Attachment()
            attachment.name = '%s.pdf' % reference
            attachment.resource = 'account.invoice,%s' % invoice.id
            attachment.type = 'data'
            with open(_file, 'rb') as file_reader:
                attachment.data = fields.Binary.cast(file_reader.read())
            to_save.append(attachment)
            to_delete.append(_file)

        if to_save:
            Attachment.save(to_save)

        for filename in to_delete:
            try:
                os.remove(filename)
            except OSError:
                pass

    @classmethod
    @ModelView.button
    def create_invoices(cls, edi_invoices):
        pool = Pool()
        Invoice = pool.get('account.invoice')
        invoices = []
        to_save = []
        for edi_invoice in edi_invoices:
            if edi_invoice.invoice:
                continue
            invoice = edi_invoice.get_invoice()
            invoice.lines = []
            for eline in edi_invoice.lines:
                line = eline.get_line()
                invoice.lines += (line,)
            invoice.on_change_lines()
            invoice.is_edi = True
            invoice.payment_type = invoice.on_change_with_payment_type()
            if invoice.bank_account is None:
                invoice._get_bank_account()
            edi_invoice.invoice = invoice
            invoices.append(invoice)
            to_save.append(edi_invoice)

        Invoice.save(invoices)
        Invoice.validate(invoices)
        Invoice.draft(invoices)
        cls.save(to_save)

        # invoice files attachment
        cls.edi_invoice_attach(to_save)

    def get_rec_name(self, name):
        parts = []
        if self.number:
            parts.append(self.number)
        if self.currency:
            parts.append(self.currency.rec_name)
        return ' — '.join(parts) or super().get_rec_name(name)

    @classmethod
    def search_rec_name(cls, name, clause):
        operator = 'AND' if clause[1].startswith(('!', 'not ')) else 'OR'
        return [operator,
            ('number', *clause[1:]),
            ('currency.rec_name', *clause[1:]),
            ]


class InvoiceEdiLineQty(ModelSQL, ModelView):
    'Invoice Edi Line Qty'
    __name__ = 'invoice.edi.line.quantity'

    type_ = fields.Selection([('47', 'Invoiced'), ('46', 'Delivered'),
        ('61', 'Returned'), ('15E', 'Without Charge')], 'Type')
    quantity = fields.Numeric('Quantity', digits=(16, 4))
    uom_char = fields.Char('Uom')
    line = fields.Many2One('invoice.edi.line', 'Line', ondelete='CASCADE')

    def search_uom(self):
        # TODO: Not implemented, now use product uom.
        pass

    def get_rec_name(self, name):
        parts = []
        if self.quantity is not None:
            parts.append(str(self.quantity))
        if self.type_:
            field = type(self).type_
            parts.append(field.translated().__get__(self, type(self)))
        return ' — '.join(parts) or super().get_rec_name(name)


class InvoiceEdiTax(ModelSQL, ModelView):
    'Invoice Edi Line Qty'
    __name__ = 'invoice.edi.tax'

    type_ = fields.Selection([
            ('VAT', 'VAT'),
            ('EXT', 'Exempt'),
            ('RET', 'IRPF'),
            ('RE', 'Equivalence Surcharge'),
            ('ACT', 'Alcohol Tax'),
            ('ENV', 'Gree Dot'),
            ('IGIC', 'IGIC')], 'Type')
    percent = fields.Numeric('Percent', digits=(16, 2))
    tax_amount = fields.Numeric('Tax Amount', digits=(16, 2))
    base_amount = fields.Numeric('Base Amount', digits=(16, 2))
    line = fields.Many2One('invoice.edi.line', 'Line', ondelete='CASCADE')
    edi_invoice = fields.Many2One('invoice.edi', 'Invoice', ondelete='CASCADE')
    comment = fields.Text('Comment')

    def search_tax(self):
        # TODO: Not implementd, now use product tax
        pass

    def get_rec_name(self, name):
        parts = []
        if self.type_:
            field = type(self).type_
            parts.append(field.translated().__get__(self, type(self)))
        if self.percent is not None:
            parts.append(str(self.percent))
        return ' — '.join(parts) or super().get_rec_name(name)


class InvoiceEdiLine(ModelSQL, ModelView):
    'Invoice Edi Line'
    __name__ = 'invoice.edi.line'

    edi_invoice = fields.Many2One('invoice.edi', 'Invoice', ondelete='CASCADE')
    code = fields.Char('Code')
    code_type = fields.Selection([
            (None, ''),
            ('EAN', 'EAN'),
            ('EAN8', 'EAN8'),
            ('EAN12', 'UPC (EAN12)'),
            ('EAN13', 'EAN13'),
            ('EAN14', 'GTIN (EAN14)'),
            ('DUN14', 'DUN14'),
            ], 'Code Type')
    sequence = fields.Integer('Sequence')
    supplier_code = fields.Char('Supplier Code')
    purchaser_code = fields.Char('Purchaser Code')
    lot_number = fields.Char('Lot Number')
    serial_number = fields.Char('Serial Number')
    customer_code = fields.Char('Customer Code')
    producer_code = fields.Char('Producer Code')
    national_code = fields.Char('National Code')
    hibc_code = fields.Char('Healh Industry Bar Code')
    description = fields.Char('Description')
    characteristic = fields.Selection([(None, ''), ('M', 'Goods'),
        ('C', 'C')], 'Characteristic')
    qualifier = fields.Selection([(None, ''), ('F', 'Free Description')],
        'Qualifier  ')
    quantities = fields.One2Many('invoice.edi.line.quantity', 'line',
        'Quantities')
    delivery_date = fields.Char('Delivery Date')
    base_amount = fields.Numeric('Base Amount', digits=(16, 2))
    total_amount = fields.Numeric('Total Amount', digits=(16, 2))
    unit_price = fields.Numeric('Unit Price', digits=(16, 4))
    gross_price = fields.Numeric('Gross Price', digits=(16, 4))
    references = fields.One2Many('invoice.edi.reference',
        'edi_invoice_line', 'References')
    taxes = fields.One2Many('invoice.edi.tax', 'line', 'Taxes')
    discounts = fields.One2Many('invoice.edi.discount',
        'invoice_edi_line', 'Discounts')
    product = fields.Many2One('product.product', 'Product')
    quantity = fields.Function(fields.Numeric('Quantity', digits=(16, 4)),
        'invoiced_quantity')
    invoice_line = fields.Many2One('account.invoice.line', 'Invoice Line')
    note = fields.Text('Note')

    @classmethod
    def __setup__(cls):
        super(InvoiceEdiLine, cls).__setup__()

    def search_related(self, edi_invoice):
        pool = Pool()
        ProductIdentifier = pool.get('product.identifier')
        REF = Pool().get('invoice.edi.reference')
        domain = [('code', '=', self.code)]
        codes = ProductIdentifier.search(domain, limit=1)
        if not codes:
            return
        product = codes[0].product
        self.product = product

        purchases = [x.origin for x in edi_invoice.references if
            x.type_ == 'ON' and x.origin]
        self.references = []
        for purchase in purchases:
            for move in purchase.moves:
                if move.state != 'done':
                    continue
                if move.product == product:  # TODO: check for quantity?
                    ref = REF()
                    ref.type_ = 'move'
                    ref.origin = 'stock.move,%s' % move.id
                    self.references += (ref,)

    def get_line(self):
        if self.edi_invoice.type_ == '381':  # CREDIT:
            return self.get_line_credit()
        if self.references is None or len(self.references) != 1:
            raise UserError(gettext(
                'account_invoice_edi.confirm_invoice_with_reference',
                line=self.description))

        move, = self.references
        invoice_lines = []
        if move and move.origin and hasattr(move.origin, 'invoice_lines'):
            invoice_lines = [x for x in move.origin.invoice_lines
                if not x.invoice]
        if not invoice_lines or len(invoice_lines) != 1:
            raise UserError(gettext(
                'account_invoice_edi.confirm_invoice_with_invoice',
                line=self.description))

        invoice_line, = invoice_lines

        self.invoice_line = invoice_line
        return invoice_line

    def get_line_credit(self):
        move = self.references and self.references[0]
        invoice_lines = [x for x in move and move.origin.invoice_lines or []
            if not x.invoice]
        invoice_line = invoice_lines and invoice_lines[0]

        Line = Pool().get('account.invoice.line')
        line = Line()
        line.product = self.product
        line.invoice_type = 'in'
        line.quantity = self.quantity
        if self.base_amount < 0:
            line.quantity = -self.quantity
        line.party = self.edi_invoice.party
        line.type = 'line'
        line.on_change_product()
        line.on_change_account()
        line.unit_price = self.unit_price
        if self.unit_price and self.gross_price:
            line.discount_rate = Decimal(
                1 - self.unit_price / self.gross_price).quantize(
                    Decimal('.01'))
        else:
            line.unit_price = Decimal(
                self.base_amount / self.quantity).quantize(Decimal('0.0001'))
        if invoice_line:
            line.origin = invoice_line
        self.invoice_line = line
        return line

    def invoiced_quantity(self, name):
        for q in self.quantities:
            if q.type_ == '47':
                return q.quantity
        return Decimal('0')

    def read_LIN(self, message):
        def _get_code_type(code):
            # stdnum.ean only handles numbers EAN-13, EAN-8, UPC (12-digit)
            # and GTIN (EAN-14) format
            if ean.is_valid(code):
                return 'EAN%s' % str(len(code))
            # TODO DUN14
            return 'EAN'

        self.code = message.pop(0) if message else ''
        self.code_type = None
        code_type = message.pop(0) if message else ''
        if code_type == 'EN':
            self.code_type = _get_code_type(self.code)
        # Some times the provider send the EAN13 without left zeros
        # and the EAN is an EAN13 but the check fail becasue it have
        # less digits.
        if self.code_type == 'EAN' and len(self.code) < 13:
            code = self.code.zfill(13)
            if ean.is_valid(code):
                self.code = code
                self.code_type = 'EAN13'
        if message:
            self.sequence = int(message.pop(0))

    def read_PIALIN(self, message):
        self.supplier_code = message.pop(0) if message else ''
        if message:
            self.purchaser_code = message.pop(0)
        if message:
            self.lot_number = message.pop(0)
        if message:
            self.serial_number = message.pop(0)
        if message:
            self.customer_code = message.pop(0)
        if message:
            self.producer_code = message.pop(0)
        if message:
            self.national_code = message.pop(0)
        if message:
            self.hibc_code = message.pop(0)

    def read_IMDLIN(self, message):
        self.description = message.pop(0) if message else ''
        self.characteristic = message.pop(0) if message else ''
        self.qualifier = message.pop(0) if message else ''

    def read_QTYLIN(self, message):
        QTY = Pool().get('invoice.edi.line.quantity')
        qty = QTY()
        qty.type_ = message.pop(0) if message else ''
        qty.quantity = to_decimal(message.pop(0), 4) if message else Decimal(0)
        if qty.type_ == '47':
            self.quantity = qty.quantity
        if message:
            qty.uom_char = message.pop(0)
        if not getattr(self, 'quantities', False):
            self.quantities = []
        self.quantities += (qty,)

    def read_DTMLINE(self, message):
        self.delivery_date = to_date(message.pop(0)) if message else None

    def read_MOALIN(self, message):
        self.base_amount = to_decimal(message.pop(0)
            ) if message else Decimal(0)
        if message:
            self.total_amount = to_decimal(message.pop(0))

    def read_PRILIN(self, message):
        type_ = message.pop(0)
        if type_ == 'AAA':
            self.unit_price = to_decimal(message.pop(0), 4
                ) if message else Decimal(0)
        elif type_ == 'AAB':
            self.gross_price = to_decimal(message.pop(0), 4
                ) if message else Decimal(0)

    def read_RFFLIN(self, message):
        REF = Pool().get('invoice.edi.reference')
        ref = REF()
        ref.type_ = message.pop(0) if message else ''
        ref.value = message.pop(0) if message else ''
        ref.search_reference()
        if message:
            ref.line_number = message.pop(0) if message else ''
        if not getattr(self, 'references', False):
            self.references = []
        self.references += (ref,)

    def read_TAXLIN(self, message):
        Tax = Pool().get('invoice.edi.tax')
        tax = Tax()
        tax.type_ = message.pop(0) if message else ''
        tax.percent = to_decimal(message.pop(0)) if message else Decimal(0)
        if message:
            tax.tax_amount = to_decimal(message.pop(0))
        if not getattr(self, 'taxes', False):
            self.taxes = []
        self.taxes += (tax,)

    def read_TXTLIN(self, message):
        self.note = message.pop(0) if message else ''

    def read_ALCLIN(self, message):
        Discount = Pool().get('invoice.edi.discount')
        discount = Discount()
        discount.type_ = message.pop(0) if message else ''
        discount.sequence = int(message.pop(0) or 0) if message else 0
        discount.discount = message.pop(0) if message else ''
        discount.percent = to_decimal(message.pop(0)
            ) if message else Decimal(0)
        discount.amount = to_decimal(message.pop(0)) if message else Decimal(0)
        if not getattr(self, 'discounts', False):
            self.discounts = []
        self.discounts += (discount,)

    def get_rec_name(self, name):
        parts = []
        if self.code:
            parts.append(self.code)
        if self.description:
            parts.append(self.description)
        return ' — '.join(parts) or super().get_rec_name(name)

    @classmethod
    def search_rec_name(cls, name, clause):
        operator = 'AND' if clause[1].startswith(('!', 'not ')) else 'OR'
        return [operator,
            ('code', *clause[1:]),
            ('description', *clause[1:]),
            ]


class Invoice(metaclass=PoolMeta):
    __name__ = 'account.invoice'

    is_edi = fields.Boolean('Is EDI',
        states={
            'invisible': Eval('type') != 'out',
        },
        help='Use EDI protocol for this invoice')
    edi_sent = fields.Boolean('Edi Sent',
        states={
            'invisible': ~Eval('is_edi'),
        }, help='The invoice has been sent to EDI')
    edi_invoices = fields.One2Many('invoice.edi', 'invoice',
        'Edi Invoices',
        states={
            'invisible': ~Eval('is_edi'),
        })
    edi_document_type = fields.Function(fields.Selection([
            ('', 'Nothing'),
            ('380', 'Invoice'),
            ('381', 'Credit Invoice'),
            ('325', 'Pro-forma'),
            ], 'EDI Document Type'), 'get_edi_document_type')

    # EDI FIELDS
    edi_nadsco = fields.Function(fields.Char('NADSCO'), 'get_NADSCO')
    edi_nadbco = fields.Function(fields.Char('NADBCO'), 'get_NADBCO')
    edi_nadsu = fields.Function(fields.Char('NADSU'), 'get_NADSU')
    edi_nadby = fields.Function(fields.Char('NADBY'), 'get_NADBY')
    edi_nadii = fields.Function(fields.Char('NADII'), 'get_NADII')
    edi_nadiv = fields.Function(fields.Char('NADIV'), 'get_NADIV')
    edi_naddp = fields.Function(fields.Char('NADDP'), 'get_NADDP')
    edi_nadpr = fields.Function(fields.Char('NADPR'), 'get_NADPR')
    edi_nadpe = fields.Function(fields.Char('NADPE'), 'get_NADPE')

    @classmethod
    def __setup__(cls):
        super().__setup__()
        cls._check_modify_exclude.update(['is_edi', 'edi_sent'])
        cls._buttons.update({
                'generate_edi_file': {
                    'invisible': (
                        Not(Eval('is_edi'))
                        | (Eval('type') != 'out')
                        | (Eval('state').in_(['draft', 'cancel']))
                        )},
                })

    @classmethod
    def __register__(cls, module_name):
        table = cls.__table_handler__(module_name)
        cursor = Transaction().connection.cursor()
        sql_table = cls.__table__()

        # Field name change:
        if table.column_exist('use_edi'):
            table.column_rename('use_edi', 'is_edi')

        has_is_edi = table.column_exist('is_edi')
        has_edi_sent = table.column_exist('edi_sent')
        super().__register__(module_name)

        if has_is_edi and not has_edi_sent:
            cursor.execute(*sql_table.update(
                    [sql_table.edi_sent], [True],
                    where=(
                        (sql_table.type == 'out') &
                        (sql_table.is_edi == True) &
                        sql_table.state.in_(['posted', 'paid'])
                        )
                    ))

    @classmethod
    def view_attributes(cls):
        return super().view_attributes() + [
            ('/form//notebook/page[@id="edi"]', 'states', {'invisible': Eval('type') != 'out'}),
            ]

    @staticmethod
    def default_is_edi():
        return False

    @staticmethod
    def default_edi_sent():
        return False

    @fields.depends('type', 'party')
    def _party_forces_edi_invoice(self):
        return bool(self.type == 'out' and self.party
            and self.party.force_edi_invoice)

    @fields.depends('lines')
    def _get_origin_sale_reference(self):
        pool = Pool()
        try:
            SaleLine = pool.get('sale.line')
        except KeyError:
            return None

        references = []
        for line in self.lines:
            origin = line.origin
            sale = (origin.sale
                if origin and isinstance(origin, SaleLine) else None)
            reference = sale.reference if sale else None
            if reference and reference not in references:
                references.append(reference)
        return references[0] if references else None

    @fields.depends('is_edi', 'reference')
    def set_edi_defaults_from_party(self):
        if self._party_forces_edi_invoice():
            self.is_edi = True
            if not self.reference:
                sale_reference = self._get_origin_sale_reference()
                if sale_reference:
                    self.reference = sale_reference

    @classmethod
    def copy(cls, invoices, default=None):
        if default is None:
            default = {}
        else:
            default = default.copy()
        default.setdefault('is_edi', False)
        default.setdefault('edi_sent', False)
        default.setdefault('edi_invoices', None)
        return super().copy(invoices, default=default)

    @fields.depends(methods=['set_edi_defaults_from_party'])
    def on_change_party(self):
        super().on_change_party()
        self.set_edi_defaults_from_party()

    @fields.depends(methods=['set_edi_defaults_from_party'])
    def on_change_lines(self):
        super().on_change_lines()
        self.set_edi_defaults_from_party()

    def get_edi_sale(self):
        pool = Pool()
        edi_sale = None

        try:
            SaleLine = pool.get('sale.line')
            EdiSale = pool.get('edi.sale')
        except KeyError:
            return edi_sale

        if self.is_edi:
            sales = []
            for line in self.lines:
                if (line.origin and isinstance(line.origin, SaleLine)
                        and line.origin.sale and line.origin.sale.origin
                        and isinstance(line.origin.sale.origin, EdiSale)):
                    sales.append(line.origin.sale.origin)
            if len(set(sales)):
                edi_sale = sales[0]
            elif len(set(sales)) > 1:
                # TODO: in this case, we have two or more edi sales in one
                # invoice, for now, we pic the first one we found
                edi_sale = sales[0]
        return edi_sale

    def get_edi_sale_party_by_type(self, type_):
        edi_sale = self.get_edi_sale()
        if not edi_sale:
            return None
        for edi_party in edi_sale.parties:
            if edi_party.type_ == type_:
                return edi_party
        return None

    @property
    def edi_sale_document_type(self):
        edi_sale = self.get_edi_sale()
        if not edi_sale:
            return None
        return getattr(edi_sale, 'document_type', None)

    @property
    def is_aldi_edi(self):
        return self.edi_sale_document_type == ALDI_ORDERS_DOCUMENT_TYPE

    @property
    def edi_delivery_date(self):
        edi_sale = self.get_edi_sale()
        if edi_sale:
            for field in ('delivery_date', 'last_delivery_date',
                    'first_delivery_date', 'document_date'):
                value = getattr(edi_sale, field, None)
                if value:
                    return value

        dates = []
        for line in self.lines:
            for move in getattr(line, 'stock_moves', []):
                shipment = getattr(move, 'shipment', None)
                if not shipment:
                    continue
                for field in ('effective_date', 'planned_date'):
                    value = getattr(shipment, field, None)
                    if value:
                        dates.append(value)
        if dates:
            return min(dates)
        return self.invoice_date

    @property
    def edi_due_date(self):
        if getattr(self, 'move', None):
            for line in getattr(self.move, 'lines', []):
                maturity_date = getattr(line, 'maturity_date', None)
                if maturity_date:
                    return maturity_date
        return None

    @property
    def edi_fii_su_account(self):
        bank_accounts = []
        if getattr(self, 'bank_account', None):
            bank_accounts.append(self.bank_account)
        bank_accounts.extend(getattr(self.company.party, 'bank_accounts', []))
        for account in bank_accounts:
            for number in getattr(account, 'numbers', []):
                if number.type == 'iban' and number.number:
                    return number.number.replace(' ', '')
        return ''

    def _get_country_code(self, address):
        if address and address.country and address.country.code:
            return address.country.code
        return ''

    def _get_nadsu_data(self):
        data = {
            'type': 'NADSU',
            'edi_operational': None,
            'name': None,
            'trade_register': None,
            'street': None,
            'city': None,
            'zip': None,
            'vat': None,
            'country_code': None,
            'cip': None,
            }
        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADSU', self.company.party)
            if edi_party:
                data['edi_operational'] = edi_party.edi_code or None
                data['name'] = edi_party.name or None
                data['street'] = edi_party.street or None
                data['city'] = edi_party.city or None
                data['zip'] = edi_party.zip or None
                data['vat'] = edi_party.vat or None
                data['country_code'] = edi_party.country_code or None
                data['cip'] = edi_party.cip or None

        if self.company:
            address = (
                self.company.party.addresses and self.company.party.addresses[0])
            if not data['edi_operational']:
                data['edi_operational'] = (
                    self.company.party.edi_operational_point_head or '')
            if not data['name']:
                data['name'] = self.company.party.name or ''
            if not data['trade_register']:
                data['trade_register'] = self.company.trade_register or ''
            if not data['street']:
                data['street'] = (
                    address and address.street
                    and address.street.replace('\n', '') or '')
            if not data['city']:
                data['city'] = address and address.city or ''
            if not data['zip']:
                data['zip'] = address and address.postal_code or ''
            if not data['vat']:
                data['vat'] = (
                    self.company.party.tax_identifier
                    and self.company.party.tax_identifier.code or '')
            if not data['country_code']:
                data['country_code'] = self._get_country_code(address)
        return data

    def _get_nadby_party(self):
        if self.sales:
            return self.sales[0].party
        return self.party

    def _get_nadby_data(self):
        data = {
            'type': 'NADBY',
            'edi_operational': None,
            'name': None,
            'street': None,
            'city': None,
            'zip': None,
            'vat': None,
            'section': None,
            'country_code': None,
            }
        party = self._get_nadby_party()
        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADBY', self.party)
            if edi_party:
                data['edi_operational'] = edi_party.edi_code or None
                data['name'] = edi_party.name or None
                data['street'] = edi_party.street or None
                data['city'] = edi_party.city or None
                data['zip'] = edi_party.zip or None
                data['vat'] = (edi_party.vat or (edi_party.party.tax_identifier
                        and edi_party.party.tax_identifier.code) or None)
                data['section'] = edi_party.section or None
                data['country_code'] = edi_party.country_code or None

        if party:
            address = party.addresses and party.addresses[0]
            if not data['edi_operational']:
                data['edi_operational'] = party.edi_operational_point_head or ''
            if not data['name']:
                data['name'] = party.name or ''
            if not data['street']:
                data['street'] = (
                    address and address.street
                    and address.street.replace('\n', '') or '')
            if not data['city']:
                data['city'] = address and address.city or ''
            if not data['zip']:
                data['zip'] = address and address.postal_code or ''
            if not data['vat']:
                data['vat'] = (
                    party.tax_identifier and party.tax_identifier.code or '')
            if not data['section']:
                data['section'] = ''
            if not data['country_code']:
                data['country_code'] = self._get_country_code(address)
        return data

    def _get_nadiv_data(self):
        data = {
            'type': 'NADIV',
            'edi_operational': None,
            'name': None,
            'street': None,
            'city': None,
            'zip': None,
            'vat': None,
            'country_code': None,
            }
        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADIV', self.party)
            if edi_party:
                data['edi_operational'] = edi_party.edi_code or None
                data['name'] = edi_party.name or None
                data['street'] = edi_party.street or None
                data['city'] = edi_party.city or None
                data['zip'] = edi_party.zip or None
                data['country_code'] = edi_party.country_code or None

        if self.invoice_address:
            if not data['edi_operational']:
                data['edi_operational'] = self.invoice_address.edi_ean or ''
            if not data['name']:
                data['name'] = self.invoice_address.party.name or ''
            if not data['street']:
                data['street'] = (self.invoice_address.street
                    and self.invoice_address.street.replace('\n', '') or '')
            if not data['city']:
                data['city'] = self.invoice_address.city or ''
            if not data['zip']:
                data['zip'] = self.invoice_address.postal_code or ''
            if not data['vat']:
                data['vat'] = (
                    self.invoice_address.party.tax_identifier
                    and self.invoice_address.party.tax_identifier.code or '')
            if not data['country_code']:
                data['country_code'] = self._get_country_code(
                    self.invoice_address)
        return data

    def _get_shipment_address(self):
        if hasattr(self, 'shipment_address') and self.shipment_address:
            return self.shipment_address
        if self.party:
            for address in self.party.addresses:
                if address.delivery:
                    return address
        return None

    def _get_naddp_data(self):
        data = {
            'type': 'NADDP',
            'edi_operational': None,
            'name': None,
            'street': None,
            'city': None,
            'zip': None,
            'vat': None,
            'country_code': None,
            }
        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADDP', self.party)
            if edi_party:
                data['edi_operational'] = edi_party.edi_code or None
                data['name'] = edi_party.name or None
                data['street'] = edi_party.street or None
                data['city'] = edi_party.city or None
                data['zip'] = edi_party.zip or None
                data['vat'] = edi_party.vat or None
                data['country_code'] = edi_party.country_code or None

        shipment_address = self._get_shipment_address()
        if shipment_address:
            if not data['edi_operational']:
                data['edi_operational'] = shipment_address.edi_ean or ''
            if not data['name']:
                data['name'] = shipment_address.party.name or ''
            if not data['street']:
                data['street'] = (
                    shipment_address.street
                    and shipment_address.street.replace('\n', '') or '')
            if not data['city']:
                data['city'] = shipment_address.city or ''
            if not data['zip']:
                data['zip'] = shipment_address.postal_code or ''
            if not data['vat']:
                data['vat'] = (
                    shipment_address.party.tax_identifier
                    and shipment_address.party.tax_identifier.code or '')
            if not data['country_code']:
                data['country_code'] = self._get_country_code(
                    shipment_address)
        return data

    @property
    def edi_aldi_nadsu(self):
        data = self._get_nadsu_data()
        return '|'.join(str(v or '') for v in [
                data['type'], data['edi_operational'], data['name'], '',
                data['street'], data['city'], data['zip'], data['vat'], '',
                '', '', '', '', data['country_code'], '', data['cip']])

    @property
    def edi_aldi_nadby(self):
        data = self._get_nadby_data()
        return '|'.join(str(v or '') for v in [
                data['type'], data['edi_operational'], data['name'],
                data['street'], data['city'], data['zip'], data['vat'], '',
                data['country_code']])

    @property
    def edi_aldi_nadiv(self):
        data = self._get_nadiv_data()
        if not data['edi_operational'] and not self.invoice_address:
            return ''
        return '|'.join(str(v or '') for v in [
                data['type'], data['edi_operational'], data['name'],
                data['street'], data['city'], data['zip'], data['vat'], '',
                '', data['country_code']])

    @property
    def edi_aldi_naddp(self):
        data = self._get_naddp_data()
        return '|'.join(str(v or '') for v in [
                data['type'], data['edi_operational'], data['name'],
                data['street'], data['city'], data['zip'],
                data['country_code'], data['vat']])

    @property
    def edi_template_name(self):
        if self.is_aldi_edi:
            return 'invoice_out_edi_template_aldi.jinja2'
        return 'invoice_out_edi_template.jinja2'

    def _edi_round(self, amount):
        if self.currency:
            return self.currency.round(amount)
        return amount

    def _get_edi_taxes(self, lines):
        taxes = {}
        for line, is_discount in lines:
            for tax_line in line._get_taxes().values():
                tax = tax_line.tax
                key = tax.id
                if key not in taxes:
                    taxes[key] = {
                        'tax': tax,
                        'rate': tax.rate or Decimal(0),
                        'base': Decimal(0),
                        'amount': Decimal(0),
                        'discount_amount': Decimal(0),
                        }
                values = taxes[key]
                values['base'] += tax_line.base
                values['amount'] += tax_line.amount
                if is_discount:
                    values['discount_amount'] += tax_line.base
        for values in taxes.values():
            values['base'] = self._edi_round(values['base'])
            values['amount'] = self._edi_round(values['amount'])
            values['discount_amount'] = self._edi_round(
                values['discount_amount'])
            values['absolute_discount_amount'] = abs(
                values['discount_amount'])
        return sorted(taxes.values(), key=lambda values: (
                values['tax'].sequence is None,
                values['tax'].sequence or 0,
                values['tax'].id))

    @property
    def edi_data(self):
        Configuration = Pool().get('invoice.edi.configuration')
        configuration = Configuration(1)
        discount_products = {p.id for p in configuration.discount_products}
        no_edi_products = {p.id for p in configuration.no_edi_products}

        groups = []
        global_discounts = []
        for line in self.lines:
            if getattr(line, 'type', None) != 'line':
                continue
            product_id = line.product.id if line.product else None
            is_edi_sale_line = (line.has_edi_sale_origin
                and line.get_is_edi(None))
            configurable = not is_edi_sale_line
            if configurable and product_id in discount_products:
                amount = (Decimal(str(line.quantity or 0))
                    * Decimal(str(line.unit_price or 0)))
                invoice_amount = Decimal(str(self.total_amount or 0))
                if ((invoice_amount >= 0 and amount >= 0)
                        or (invoice_amount < 0 and amount <= 0)):
                    raise UserError(gettext(
                            'account_invoice_edi.msg_invalid_discount_line',
                            line=(getattr(line, 'description', None)
                                or line.product.rec_name)))
                amount = self._edi_round(amount)
                discount = {
                    'line': line,
                    'amount': amount,
                    'absolute_amount': abs(amount),
                    }
                global_discounts.append(discount)
                continue
            if configurable and product_id in no_edi_products:
                continue
            if not (line.has_edi_sale_origin
                    or (line.code_ean13 and line.amount != 0)
                    or line.is_edi):
                continue
            group = {
                'line': line,
                }
            groups.append(group)

        summary_tax_sources = []
        shipments_reference = set()
        untaxed_amount = Decimal(0)
        discount_amount = Decimal(0)
        for group in groups:
            line = group['line']
            group['amount'] = self._edi_round(Decimal(str(line.amount or 0)))
            tax_sources = [(line, False)]
            group['taxes'] = self._get_edi_taxes(tax_sources)
            summary_tax_sources.extend(tax_sources)
            shipments_reference.update(line.shipments_reference)
            untaxed_amount += group['amount']

        for discount in global_discounts:
            summary_tax_sources.append((discount['line'], True))
            untaxed_amount += discount['amount']
            discount_amount += discount['amount']

        taxes = self._get_edi_taxes(summary_tax_sources)
        untaxed_amount = self._edi_round(untaxed_amount)
        tax_amount = self._edi_round(sum(
                (tax['amount'] for tax in taxes), Decimal(0)))
        return {
            'lines': groups,
            'global_discounts': global_discounts,
            'line_count': len(groups),
            'shipments_reference': sorted(shipments_reference),
            'untaxed_amount': untaxed_amount,
            'base_amount': untaxed_amount,
            'discount_amount': self._edi_round(discount_amount),
            'absolute_discount_amount': abs(
                self._edi_round(discount_amount)),
            'tax_amount': tax_amount,
            'total_amount': self._edi_round(untaxed_amount + tax_amount),
            'taxes': taxes,
            }

    def get_edi_party(self, type, party):
        edi_sale = self.get_edi_sale()

        if edi_sale:
            for edi_party in edi_sale.parties:
                if edi_party.type_ == type and edi_party.party == party:
                    return edi_party
        return None

    def get_NADSCO_fields(self):
        return ['type', 'edi_operational', 'company_party_name',
            'company_trade_register', 'company_party_address_street',
            'company_party_address_city', 'company_party_address_zip',
            'company_party_identifier']

    def get_NADSCO(self, name):
        edi_fields = {}
        edi_fields = {f: None for f in self.get_NADSCO_fields()}
        edi_fields['type'] = 'NADSCO'

        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADSCO', self.company.party)
            if edi_party:
                edi_fields['edi_operational'] = (edi_party.edi_code or None)
                edi_fields['company_party_name'] = (edi_party.name or None)
                edi_fields['company_trade_register'] = (None)
                edi_fields['company_party_address_street'] = (
                    edi_party.street or None)
                edi_fields['company_party_address_city'] = (
                    edi_party.city or None)
                edi_fields['company_party_address_zip'] = (
                    edi_party.zip or None)
                edi_fields['company_party_identifier'] = (None)

        if self.company:
            address = self.company.party.addresses and self.company.party.addresses[0]
            if not edi_fields['edi_operational']:
                edi_fields['edi_operational'] = (
                    self.company.party.edi_operational_point_head or '')
            if not edi_fields['company_party_name']:
                edi_fields['company_party_name'] = (
                    self.company.party.name or '')
            if not edi_fields['company_trade_register']:
                edi_fields['company_trade_register'] = (
                    self.company.trade_register or '')
            if not edi_fields['company_party_address_street']:
                edi_fields['company_party_address_street'] = (
                    address and address.street and
                    address.street.replace('\n', '') or '')
            if not edi_fields['company_party_address_city']:
                edi_fields['company_party_address_city'] = (
                    address and address.city or '')
            if not edi_fields['company_party_address_zip']:
                edi_fields['company_party_address_zip'] = (
                    address and address.postal_code or '')

        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_NADBCO_fields(self):
        return ['type', 'edi_operational', 'invoice_party_name',
            'invoice_address_street', 'invoice_address_city',
            'invoice_address_zip', 'invoice_party_identifier_code',
            'invoice_address_country_code']

    def get_NADBCO(self, name):
        edi_fields = {}
        edi_fields = {f: None for f in self.get_NADBCO_fields()}
        edi_fields['type'] = 'NADBCO'

        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADBCO', self.party)
            if edi_party:
                edi_fields['edi_operational'] = (edi_party.edi_code or None)
                edi_fields['invoice_party_name'] = (edi_party.name or None)
                edi_fields['invoice_address_street'] = (edi_party.street
                    or None)
                edi_fields['invoice_address_city'] = (edi_party.city or None)
                edi_fields['invoice_address_zip'] = (edi_party.zip or None)
                edi_fields['invoice_party_identifier_code'] = (None)
                edi_fields['invoice_address_country_code'] = (
                    edi_party.country_code or None)

        if self.party:
            address = self.party.addresses and self.party.addresses[0]
            if not edi_fields['edi_operational']:
                edi_fields['edi_operational'] = (
                    self.party.edi_operational_point_head or '')
            if not edi_fields['invoice_party_name']:
                edi_fields['invoice_party_name'] = (self.party.name or '')
            if not edi_fields['invoice_address_street']:
                edi_fields['invoice_address_street'] = (
                    address and address.street
                    and address.street.replace('\n', '') or '')
            if not edi_fields['invoice_address_city']:
                edi_fields['invoice_address_city'] = (
                    address and address.city or '')
            if not edi_fields['invoice_address_zip']:
                edi_fields['invoice_address_zip'] = (
                    address and address.postal_code or '')
            if not edi_fields['invoice_address_country_code']:
                edi_fields['invoice_address_country_code'] = (
                    address and address.country and address.country.code)

        # The NADBCO line have an empty value at the end, add one element
        # more to edi_fields dictionary:
        edi_fields[None] = ''

        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_NADSU_fields(self):
        return ['type', 'edi_operational', 'company_party_name',
            'company_trade_register', 'company_party_address_street',
            'company_party_address_city', 'company_party_address_zip',
            'company_party_identifier', 'company_party_cip']

    def get_NADSU(self, name):
        data = self._get_nadsu_data()
        edi_fields = {f: None for f in self.get_NADSU_fields()}
        edi_fields['type'] = data['type']
        edi_fields['edi_operational'] = data['edi_operational']
        edi_fields['company_party_name'] = data['name']
        edi_fields['company_trade_register'] = data['trade_register']
        edi_fields['company_party_address_street'] = data['street']
        edi_fields['company_party_address_city'] = data['city']
        edi_fields['company_party_address_zip'] = data['zip']
        edi_fields['company_party_identifier'] = data['vat']
        edi_fields['company_party_cip'] = None
        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_NADBY_fields(self):
        return ['type', 'edi_operational', 'party_name',
            'party_address_street', 'party_address_city', 'party_address_zip',
            'party_identifier_code', 'edi_section']

    def get_NADBY(self, name):
        data = self._get_nadby_data()
        edi_fields = {f: None for f in self.get_NADBY_fields()}
        edi_fields['type'] = data['type']
        edi_fields['edi_operational'] = data['edi_operational']
        edi_fields['party_name'] = data['name']
        edi_fields['party_address_street'] = data['street']
        edi_fields['party_address_city'] = data['city']
        edi_fields['party_address_zip'] = data['zip']
        edi_fields['party_identifier_code'] = data['vat']
        edi_fields['edi_section'] = data['section']
        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_NADII_fields(self):
        return ['type', 'company_edi_operational', 'company_party_name',
            'company_party_address_street', 'company_party_address_city',
            'company_party_address_zip', 'company_party_identifier_code',
            'company_party_address_country_code']

    def get_NADII(self, name):
        edi_fields = {}
        edi_fields = {f: None for f in self.get_NADII_fields()}
        edi_fields['type'] = 'NADII'

        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADII', self.company.party)
            if edi_party:
                edi_fields['company_edi_operational'] = (
                    edi_party.edi_code or None)
                edi_fields['company_party_name'] = (edi_party.name or None)
                edi_fields['company_party_address_street'] = (
                    edi_party.street or None)
                edi_fields['company_party_address_city'] = (
                    edi_party.city or None)
                edi_fields['company_party_address_zip'] = (
                    edi_party.zip or None)
                edi_fields['company_party_address_country_code'] = (
                    edi_party.country_code or None)

        if self.company:
            address = self.company.party.addresses and self.company.party.addresses[0]
            if not edi_fields['company_edi_operational']:
                edi_fields['company_edi_operational'] = (
                    self.company.party.edi_operational_point_head or '')
            if not edi_fields['company_party_name']:
                edi_fields['company_party_name'] = (
                    self.company.party.name or '')
            if not edi_fields['company_party_address_street']:
                edi_fields['company_party_address_street'] = (
                    address and address.street
                    and address.street.replace('\n', '') or '')
            if not edi_fields['company_party_address_city']:
                edi_fields['company_party_address_city'] = (
                    address and address.city or '')
            if not edi_fields['company_party_address_zip']:
                edi_fields['company_party_address_zip'] = (
                    address and address.postal_code or '')
            if not edi_fields['company_party_address_country_code']:
                edi_fields['company_party_address_country_code'] = (
                    address and address.country and address.country.code)

        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_NADIV_fields(self):
        return ['type', 'address_edi_ean', 'address_party_name',
            'address_street', 'address_city', 'address_zip',
            'address_party_identifier']

    def get_NADIV(self, name):
        data = self._get_nadiv_data()
        edi_fields = {f: None for f in self.get_NADIV_fields()}
        edi_fields['type'] = data['type']
        edi_fields['address_edi_ean'] = data['edi_operational']
        edi_fields['address_party_name'] = data['name']
        edi_fields['address_street'] = data['street']
        edi_fields['address_city'] = data['city']
        edi_fields['address_zip'] = data['zip']
        edi_fields['address_party_identifier'] = None
        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_NADDP_fields(self):
        return ['type', 'shipment_address_edi_ean',
            'shipment_address_party_name', 'shipment_address_street',
            'shipment_address_city', 'shipment_address_zip']

    def get_NADDP(self, name):
        data = self._get_naddp_data()
        edi_fields = {f: None for f in self.get_NADDP_fields()}
        edi_fields['type'] = data['type']
        edi_fields['shipment_address_edi_ean'] = data['edi_operational']
        edi_fields['shipment_address_party_name'] = data['name']
        edi_fields['shipment_address_street'] = data['street']
        edi_fields['shipment_address_city'] = data['city']
        edi_fields['shipment_address_zip'] = data['zip']
        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_NADPR_fields(self):
        return ['type', 'edi_ean']

    def get_NADPR(self, name):
        edi_fields = {}
        edi_fields = {f: None for f in self.get_NADPR_fields()}
        edi_fields['type'] = 'NADPR'

        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADPR', self.party)
            if edi_party:
                edi_fields['edi_ean'] = (edi_party.edi_code or None)

        if self.party:
            if not edi_fields['edi_ean']:
                if self.party.edi_operational_point_pay:
                    edi_fields['edi_ean'] = (
                        self.party.edi_operational_point_pay or '')
                else:
                    edi_fields['edi_ean'] = (
                        self.invoice_address.edi_ean or '')

        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_NADPE_fields(self):
        return ['type', 'company_edi_operational']

    def get_NADPE(self, name):
        edi_fields = {}
        edi_fields = {f: None for f in self.get_NADPE_fields()}
        edi_fields['type'] = 'NADPE'

        edi_sale = self.get_edi_sale()
        if edi_sale and edi_sale.parties:
            edi_party = self.get_edi_party('NADPE', self.party)
            if edi_party:
                edi_fields['company_edi_operational'] = (
                    edi_party.edi_code or None)

        if self.company:
            if not edi_fields['company_edi_operational']:
                edi_fields['company_edi_operational'] = (
                    self.company.party.edi_operational_point_head or '')

        return '|'.join(edi or '' for edi in edi_fields.values())

    def get_edi_document_type(self, name):
        if self.state in ('draft', 'cancel'):
            return ''
        if self.total_amount < 0:
            # Credit Invoice
            return '381'
        elif self.state == 'validated':
            # Pro-forma
            return '325'
        # Invoice
        return '380'

    @classmethod
    def run_generate_edi_file(cls):
        invoices = cls.search([
            ('type', '=', 'out'),
            ('state', 'in', ['posted', 'paid']),
            ('is_edi', '=', True),
            ('edi_sent', '=', False),
            ])
        cls.generate_edi_file(invoices)

    @classmethod
    @ModelView.button
    def generate_edi_file(cls, invoices):
        pool = Pool()
        Configuration = pool.get('invoice.edi.configuration')
        Warning = pool.get('res.user.warning')

        sql_table = cls.__table__()
        cursor = Transaction().connection.cursor()

        post_edi_invoice = Transaction().context.get('post_edi_invoice', False)
        if post_edi_invoice:
            configuration = Configuration(1)
            if not configuration.automatic_edi_invoice_out:
                return

        to_edi_sent = []
        for invoice in invoices:
            if (invoice.type == 'out'
                    and invoice.state in ['posted', 'paid']
                    and invoice.is_edi
                    and not invoice.edi_sent
                    ):
                if post_edi_invoice:
                    warning_name = '%s.send_edi_invoice' % invoice
                    if Warning.check(warning_name):
                        raise UserWarning(warning_name, gettext(
                                'account_invoice_edi.msg_send_edi_invoice',
                                invoice=invoice.number))
                invoice.generate_edi()
                to_edi_sent.append(invoice.id)
        if to_edi_sent:
            cursor.execute(*sql_table.update(
                columns=[sql_table.edi_sent],
                values=[True],
                where=sql_table.id.in_(to_edi_sent)
                ))

    def generate_edi(self):
        pool = Pool()
        InvoiceConfiguration = pool.get('invoice.edi.configuration')
        config = InvoiceConfiguration(1)

        template_name = self.edi_template_name
        result_name = 'invoice_{}.PLA'.format(
            self.number.replace('/', '-') or self.id)
        template_path = os.path.join(MODULE_PATH, template_name)
        try:
            result_path = os.path.join(config.outbox_path_edi, result_name)
        except Exception:
            raise UserError(gettext('account_invoice_edi.msg_path_not_found'))
        if self.type == 'out' and self.is_edi:
            with open(template_path) as file_:
                template = Template(file_.read())
            edi_file = template.render({'invoice': self})
            # Ensure all characters are valid latin-1
            edi_file = edi_file.encode('latin-1', errors='ignore').decode('latin-1')
            for count in range(retry, -1, -1):
                if not os.path.exists(result_path):
                    try:
                        with open(result_path, 'w', encoding='latin-1') as f:
                            f.write(edi_file)
                        break
                    except OSError:
                        if not count:
                            raise
                        else:
                            time.sleep(0.02 * (retry - count))

    @classmethod
    def post(cls, invoices):
        pool = Pool()
        Warning = pool.get('res.user.warning')

        super(Invoice, cls).post(invoices)

        differences = []
        for invoice in invoices:
            if invoice.type == 'out' or not invoice.is_edi:
                continue
            if not invoice.edi_invoices:
                continue
            edi_invoice = invoice.edi_invoices[-1]
            if edi_invoice.differences_state == 'difference':
                differences.append(invoice)

        if differences:
            key = 'confirm_invoice_with_difference_%s' % (
                    "_".join([str(x.id) for x in differences]))
            if Warning.check(key):
                raise UserWarning(key, gettext(
                        'account_invoice_edi.confirm_invoice_with_difference',
                        invoices=",".join([x.reference for x in differences])))
        with Transaction().set_context(post_edi_invoice=True):
            cls.generate_edi_file([
                    invoice for invoice in invoices
                    if invoice.type == 'out' and invoice.is_edi
                    and invoice.state in ['posted', 'paid']
                    and not invoice.edi_sent])

    @property
    @fields.depends('lines')
    def shipments_reference(self):
        numbers = []
        for line in self.lines:
            numbers.extend(line.shipments_reference)
        return list(set(numbers))


class InvoiceLine(metaclass=PoolMeta):
    __name__ = 'account.invoice.line'

    code_ean13 = fields.Function(fields.Char("Code EAN13"), 'get_code_ean13')
    is_edi = fields.Function(fields.Char('Is EDI'), 'get_is_edi')

    @property
    def has_edi_sale_origin(self):
        pool = Pool()
        try:
            SaleLine = pool.get('sale.line')
            EdiSale = pool.get('edi.sale')
        except KeyError:
            return False
        origin = getattr(self, 'origin', None)
        sale = getattr(origin, 'sale', None)
        sale_origin = getattr(sale, 'origin', None)
        return bool(isinstance(origin, SaleLine)
            and isinstance(sale_origin, EdiSale))

    def get_code_ean13(self, name):
        if self.product:
            for identifier in self.product.identifiers:
                if identifier.type == 'ean' and len(identifier.code) == 13:
                    return identifier.code
        return None

    @property
    def edi_uom_code(self):
        unit = getattr(self, 'unit', None)
        if not unit:
            return 'PCE'
        mapping = {
            'unit': 'PCE',
            'u': 'PCE',
            'gram': 'GRM',
            'g': 'GRM',
            'kilogram': 'KGM',
            'kg': 'KGM',
            'liter': 'LTR',
            'litre': 'LTR',
            'l': 'LTR',
            'pallet': 'PF',
            'palet': 'PF',
            'layer': 'LR',
            'capa': 'LR',
            'carton': 'CT',
            'box': 'CT',
            'caja': 'CT',
            }
        for value in (unit.symbol, unit.name):
            if not value:
                continue
            code = mapping.get(value.lower())
            if code:
                return code
        return 'PCE'

    @property
    def edi_aldi_sale_line(self):
        edi_sale = self.invoice and self.invoice.get_edi_sale()
        if not edi_sale:
            return None
        for line in edi_sale.lines:
            if self.product and line.product == self.product:
                return line
            if self.code_ean13 and line.code == self.code_ean13:
                return line
        return None

    @property
    def edi_aldi_supplier_code(self):
        if self.product and self.product.code:
            return self.product.code
        sale_line = self.edi_aldi_sale_line
        if sale_line:
            for pialin in sale_line.pialin:
                if pialin.type in ('SA', 'BP') and pialin.code:
                    return pialin.code
        return ''

    @property
    def edi_aldi_purchaser_code(self):
        sale_line = self.edi_aldi_sale_line
        if not sale_line:
            return ''
        for pialin in sale_line.pialin:
            if pialin.type in ('IN', 'UA') and pialin.code:
                return pialin.code
        return ''

    @property
    def edi_aldi_consumer_quantity(self):
        sale_line = self.edi_aldi_sale_line
        if not sale_line:
            return None
        for qty in sale_line.quantities:
            if qty.type_ == '59':
                return qty.quantity
        return None

    @property
    def edi_aldi_order_line_number(self):
        sale_line = self.edi_aldi_sale_line
        return sale_line.sequence if sale_line and sale_line.sequence else ''

    @property
    @fields.depends('stock_moves')
    def shipments_reference(self):
        values = set()
        for move in self.stock_moves:
            reference = getattr(move.shipment, 'reference', None)
            number = getattr(move.shipment, 'number', None)
            value = reference or number
            if value:
                values.add(value)
        return list(values) if values else []

    def get_is_edi(self, name):
        edi_sale = (self.invoice.get_edi_sale()
            if self.invoice else None)
        is_edi = False
        if not edi_sale:
            return is_edi
        for line in edi_sale.lines:
            if (line.product == self.product
                    and line.code == self.code_ean13
                    and line.quantity <= self.quantity):
                is_edi = True
                break
        return is_edi
