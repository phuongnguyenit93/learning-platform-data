# Chuẩn bị dữ liệu chủ, số dư đầu kỳ và chứng từ mở khi đưa hệ thống vào sử dụng

## 1. Mục tiêu của cutover trong SAP Functional

**Cutover** là giai đoạn chuyển từ hệ thống/quy trình cũ sang hệ thống SAP đang chuẩn bị vận hành thực tế (*go-live*). Trong giai đoạn này, việc chuyển dữ liệu không đơn thuần là tải một bảng Excel thành công: cần bảo đảm **người dùng có thể tiếp tục giao dịch từ đúng trạng thái đang dở**, dữ liệu chủ hợp lệ, số dư sổ cái và các sổ phụ khớp nhau, tồn kho đúng cả lượng lẫn giá trị, và không nhân đôi các giao dịch đã xử lý trước thời điểm chuyển đổi.

Đối với **SAP_FUNCTIONAL**, công việc bao gồm **cấu hình và kiểm chứng quy trình FI/CO, MM, SD, PP và logistics**, đối chiếu dữ liệu chủ với tài liệu giao dịch, bút toán và kết quả báo cáo để nhận diện sai lệch. Bài học thuộc chương **Thay đổi và chuyển đổi**, tập trung vào ba nhóm dữ liệu chính:

1. **Dữ liệu chủ (master data):** các đối tượng phải tồn tại và hợp lệ trước khi tạo giao dịch, ví dụ business partner, material, G/L, cost center, asset, BOM và warehouse data.
2. **Số dư đầu kỳ (opening balances):** vị thế kế toán và tồn kho tại thời điểm chốt nguồn, gồm G/L, AR, AP, fixed assets, inventory và các khoản phải kiểm soát khác.
3. **Chứng từ mở (open transactions/documents):** nghĩa vụ và công việc chưa hoàn tất tại ngày chuyển đổi, như PO còn nhận hàng, SO còn giao, công nợ chưa thanh toán, GR/IR chưa xử lý, đơn sản xuất chưa hoàn tất.

Người học sẽ xây được **cutover inventory**, xác định **thứ tự tải và phụ thuộc**, quy tắc **ngăn ghi nhận trùng**, bộ **reconciliation** trước/sau nạp, kịch bản rehearsal và tiêu chí **go/no-go**.

> **Giới hạn:** ví dụ sử dụng số liệu, mã và ngày **giả lập**, không đại diện cấu hình hoặc chính sách của doanh nghiệp cụ thể. Công cụ migration, đối tượng được hỗ trợ, cách ghi chứng từ và transaction code phụ thuộc bản SAP ECC/S/4HANA, mô hình triển khai, migration approach và các mở rộng. Không mặc định một công cụ có thể tự động chuyển toàn bộ lịch sử hoặc mọi open document.

## 2. Xác định điểm cắt và nguyên tắc nhất quán dữ liệu

### 2.1. Điểm cắt (cutover boundary)

Giả định để học: doanh nghiệp sử dụng SAP mới từ **00:00 ngày 01/01/2027**. Nhóm dự án thống nhất:

- **T0 – điểm chốt nguồn:** kết thúc giao dịch thuộc hệ thống cũ đến hết **31/12/2026**, với mốc thời gian, timezone và quy tắc xử lý chứng từ trễ được ghi rõ.
- **T1 – thời điểm go-live:** bắt đầu ghi giao dịch mới tại SAP theo kế hoạch phê duyệt.
- **Cửa sổ chuyển đổi:** khoảng thời gian thực hiện trích xuất, làm sạch, tải, đối chiếu và quyết định go/no-go.
- **Freeze/blackout:** phạm vi nghiệp vụ hoặc dữ liệu tạm dừng thay đổi trong hệ thống cũ/đích để tránh số liệu dịch chuyển không được ghi nhận.
- **Delta load:** phần thay đổi hợp lệ kể từ lần trích xuất trước; chỉ áp dụng khi đã thống nhất khóa nhận diện, trạng thái xử lý và cách loại trùng.

Nếu hệ thống cũ tiếp tục nhận giao dịch sau snapshot nhưng không có cơ chế kiểm soát delta, số dư nạp sang SAP có thể đúng tại **thời điểm trích xuất** mà sai tại **thời điểm bàn giao nghiệp vụ**.

### 2.2. Một sự kiện, một nơi ghi nhận giá trị

Chứng từ đã xử lý ở hệ thống cũ có thể ảnh hưởng tới **số dư đầu kỳ**, trong khi chứng từ chưa hoàn tất cần được mang sang dưới dạng **chứng từ mở**. Hai nhóm có thể liên quan nhau nhưng **không được ghi lại cùng một phát sinh kinh tế**.

Ví dụ: 60 cái vật tư đã nhận trước T0 và được bao gồm trong tồn kho cuối kỳ; chuyển nguyên đơn hàng mua 100 cái sang SAP rồi **nhập thêm toàn bộ 100 cái** sẽ đếm trùng 60 cái. Phải phân biệt **lượng đã nhận**, **lượng còn mở**, **số hàng chưa được hóa đơn** và chứng từ/khoản mục nào cần tiếp tục xử lý trên SAP.

### 2.3. Ba cách diễn giải “open” khác nhau

| Trạng thái | Ý nghĩa | Tác động khi chuyển đổi |
| --- | --- | --- |
| **Open item FI** | Một khoản công nợ chưa được clearing: AR, AP hoặc G/L open-item managed | Cần giữ partner, currency, amount, due date, assignment/reference và khóa clearing |
| **Open logistics document** | PO chưa GR đủ, SO chưa giao/billing đủ, production order chưa hoàn thành | Cần trạng thái/số lượng còn lại để tiếp tục nghiệp vụ, không tự là số dư kế toán |
| **Unsettled/uncleared balance** | GR/IR, accrual, WIP, project/order balance, clearing accounts… còn giá trị | Cần phương án chuyển sổ và đối soát bút toán/đối tượng chi phí riêng |

**Không đánh đồng “open PO amount” với AP liability:** giá trị cam kết mua chưa nhận hàng thường không phải khoản phải trả đã ghi sổ. **Không đánh đồng “open SO amount” với AR:** phần đơn hàng chưa billing thường không phải công nợ khách hàng đã hạch toán.

## 3. Phân loại dữ liệu theo nguồn và đối tượng chịu trách nhiệm

| Nhóm | Ví dụ | Chủ dữ liệu kiểm duyệt | Phụ thuộc quan trọng |
| --- | --- | --- | --- |
| **FI master** | Company code/ledger được cấu hình, G/L accounts, BP company-code data, payment terms | Finance + FI Functional | Tài khoản hợp lệ trước posting opening entries |
| **CO/PS master** | Cost centers, profit centers, internal orders, WBS, activity types | Controlling/Project Accounting | Cần hợp lệ theo ngày và trạng thái cho cost assignment |
| **MM master** | Materials, valuation class, base UoM, purchasing data, plant/storage-location views | MM + kho + costing | Material/plant/UoM/valuation phải đúng trước tồn đầu kỳ |
| **SD master** | Customer BP, sales area, shipping/pricing/tax data, partners | Sales/SD | Customer và sản phẩm phải đủ view cho open SO |
| **PP/QM master** | BOM, routing, production versions, work centers, inspection settings | PP/QM | Cần trước khi release các đơn sản xuất hoặc thực hiện GR/UD |
| **Logistics/warehouse master** | Storage location, bin, batch, serial, handling unit theo phạm vi | Warehouse/EWM/IM | Quy trình thực tế phụ thuộc tổ chức và trạng thái kho |
| **FI opening balances** | Bank, capital, provisions, G/L balances, AR/AP open items | Finance + AR/AP | Phải thống nhất nguồn trial balance và bút toán sổ phụ |
| **Asset opening data** | Asset master, acquisition values, accumulated depreciation, remaining useful life | Asset Accounting | Cần đối chiếu asset subledger ↔ FI |
| **Inventory opening** | On-hand quantity/value theo material, plant, batch, stock type | MM/warehouse + FI | Tồn vật lý, định giá, stock account phải cân |
| **Open purchasing** | PO quantities còn phải GR, service PO chưa acceptance, invoice pending | Purchasing + AP | Cần phân biệt phần GR/IR và AP đã ghi |
| **Open sales** | SO/delivery còn giao/billing, return chưa xử lý | Sales + logistics + AR | Không tạo lại AR từ đơn hàng chưa billing |
| **Open production/projects** | Production orders, WIP, project/order commitments, actual balances | PP/CO/PS | Phụ thuộc status, component stock, cost object và settlement |
| **Migration control** | Mapping, extract batches, delta, reject list, sign-off | Data migration lead + các chủ dữ liệu | Truy vết được từ nguồn đến đích, không có orphan/duplicate |

Chỉ định **một người chịu trách nhiệm nghiệp vụ** cho từng bộ dữ liệu và một người phê duyệt reconciliation. IT/Migration team chịu trách nhiệm vận chuyển dữ liệu và xử lý kỹ thuật; **Functional owner chịu trách nhiệm xác nhận ý nghĩa nghiệp vụ** và tính đúng của kết quả sau nạp.

## 4. Chuẩn bị dữ liệu chủ trước khi chuyển số dư

### 4.1. Các nguyên tắc làm sạch và mapping

1. **Chuẩn hóa mã:** thống nhất company code, plant, business partner, material, G/L, cost center, profit center, purchasing/sales organization và mã dự án; duy trì bảng ánh xạ `legacy ID → SAP ID`.
2. **Khử trùng theo khóa nghiệp vụ:** một supplier legacy có thể xuất hiện nhiều lần; không gộp chỉ theo tên hoặc mã số thuế chưa được kiểm tra; đối chiếu pháp nhân, địa chỉ, payment details và vai trò.
3. **Kiểm tra tính đầy đủ view/segment:** material có accounting view nhưng thiếu purchasing/sales/plant view vẫn không hỗ trợ luồng nghiệp vụ liên quan; BP cần role và dữ liệu đúng cấp tổ chức.
4. **Kiểm tra hiệu lực và trạng thái:** cost center bị khóa, WBS chưa release, material blocked hoặc supplier có purchase block có thể làm chứng từ mở không tiếp tục được.
5. **Kiểm tra UoM và tiền tệ:** mã UoM, conversion factors, decimals, local/document currency, payment currency, tỷ giá và tax code không được tự suy từ chuỗi mô tả.
6. **Tránh dữ liệu giả không được duyệt:** không tạo BP chung hoặc G/L “suspense” để làm cho các file open item nạp thành công khi nguyên nhân là thiếu mapping.
7. **Tách dữ liệu tham chiếu và dữ liệu giao dịch:** master phải tồn tại **trước** khi nạp open items; không tạo master lặp trong từng batch chứng từ nếu có một mã nguồn hợp lệ.
8. **Bảo vệ dữ liệu nhạy cảm:** dữ liệu ngân hàng, nhận diện khách hàng và điều khoản thương mại phải được phân quyền, mã hóa/truyền an toàn theo chính sách; môi trường thử dùng dữ liệu ẩn danh nếu được yêu cầu.

### 4.2. Bộ kiểm tra theo đối tượng

| Đối tượng master | Trường/quan hệ cần xác minh | Hệ quả khi sai |
| --- | --- | --- |
| **Business Partner** | BP category, customer/supplier roles, company-code/sales/purchasing data, reconciliation account, payment terms | AR/AP mở không gán đúng, không thể clearing/billing |
| **Material** | Material type, base/alternative UoM, plant, storage, valuation class, price control, batch/serial rules | Tồn đầu kỳ sai lượng/giá trị, GI/GR sai G/L |
| **G/L** | Chart of accounts, company-code extension, account type, open-item management, tax relevance | Không post được hoặc sai tài khoản |
| **Cost center** | Controlling area, thời gian hiệu lực, profit center, status khóa actual posting | FI/CO cost assignment bị từ chối |
| **Order/WBS** | Order type/status, settlement rule, WBS account assignment và organization | Không tiếp nhận actual/open commitment theo thiết kế |
| **Fixed asset master** | Asset class, depreciation areas, useful life, acquisition date, capitalization date | Sai nguyên giá, khấu hao lũy kế và kỳ kế tiếp |
| **BOM/routing/production version** | Validity, plant, component quantity/UoM, operations | Open production order không chạy đúng |
| **Warehouse/batch/serial** | Storage location, bin/stock category nếu áp dụng, batch characteristics, serial assignment | Có tồn FI/MM nhưng không thể cấp phát thực tế |

**Business Partner (BP)** trong S/4HANA là đầu mối tích hợp dữ liệu customer/supplier; cách chuyển đổi từ mã customer/vendor cũ, tính đồng nhất vai trò và quan hệ CVI phụ thuộc migration approach. Không gộp tùy tiện hai đối tượng legacy vì chúng cùng tên.

### 4.3. Thứ tự phụ thuộc điển hình

```mermaid
flowchart TD
    A["Tổ chức, kỳ, currencies, G/L, tài khoản kiểm soát"] --> B["Master dùng chung: BP, material, UoM, tax, profit center"]
    B --> C["Master cấp tổ chức: company, plant, purchasing/sales views"]
    C --> D["CO/PS: cost centers, orders, WBS và asset masters"]
    C --> E["PP/MM logistics: BOM, routing, storage, batches/serials"]
    D --> F["FI opening balances, AR/AP open items, assets"]
    E --> G["Inventory quantity/valuation opening"]
    F --> H["Open PO/SO/production/project theo phương án chuyển đổi"]
    G --> H
    H --> I["Reconcile, smoke test, sign-off, Go/No-Go"]
```

Đây là **thứ tự logic tham khảo**, không phải một sequence cố định cho mọi tool. Có thể cần mở **order/WBS trước khi nạp các open commitments**, hoặc nạp batch trước từng phần stock. Phải chốt dependency matrix theo đối tượng migration và công cụ thực tế.

## 5. Số dư đầu kỳ: FI, AR/AP, tài sản và tồn kho

### 5.1. Phải chọn cùng một snapshot và cùng cơ sở định giá

Dữ liệu tài chính nguồn phải được khóa theo:

- **Company code/legal entity**, ledger, accounting principle, fiscal year và **ngày hiệu lực opening**.
- **Document currency/local currency/group currency** khi có; các khoản open FX được giữ nguyên amount ngoại tệ và local equivalent theo quy tắc đã duyệt.
- **G/L và số dư debit/credit**, bao gồm khoản điều chỉnh cuối kỳ, dự phòng, phân bổ và bút toán chưa clearing.
- **Reconciliation accounts** của AR/AP và asset/stock nếu các sổ phụ tự tạo bút toán đối ứng.
- **Tình trạng close**, journal đã post, journal đang park/chưa post, reversal và các bút toán hậu kiểm.

Đối chiếu **Trial Balance nguồn đã chốt** với nguồn opening package; mọi khoản được xử lý sau snapshot phải đi vào **delta đã được kiểm soát** hoặc vào hệ thống cũ theo quy trình đặc biệt. Không lấy file AR cuối ngày này so với trial balance GL của ngày khác rồi kết luận khác biệt là do SAP.

### 5.2. General Ledger opening balance

Cần thống nhất **chiến lược nạp số dư theo từng tài khoản**:

- Tài khoản G/L có thể được nạp qua opening balance posting phù hợp.
- Các tài khoản đối ứng với **AR/AP reconciliation**, **Asset Accounting** hay **inventory valuation** thường cần xuất hiện thông qua **các đối tượng/sổ phụ tương ứng** hoặc một cơ chế migration đã thiết kế; không mặc định cộng thủ công tổng G/L rồi nạp lại chi tiết AR/AP/asset/stock.
- Với tài khoản **open-item managed**, cần phân biệt số dư tổng với **từng open item** để có thể clearing sau go-live.
- Với các khoản CO/PS hoặc WIP cần tiếp tục theo dõi, phải xác định cách chuyển cost object/balance, tránh dùng một bút toán tổng G/L để thay thế thông tin chi phí theo order.

**Kiểm soát cơ bản:** tổng debit = tổng credit theo company code, ledger và currency type, có cầu nối đến số dư nguồn. Tài khoản có số dư đúng không đủ; cần kiểm tra khoản mục nằm **đúng G/L** và đúng reconciliation/subledger.

### 5.3. Accounts Receivable / Accounts Payable

Một dòng **open AR/AP** tối thiểu cần:

| Thuộc tính | Vì sao cần |
| --- | --- |
| Legacy document + item và SAP document/reference | Phục vụ tra ngược, ngăn double migration, audit |
| Customer/supplier BP và company code | Clearing và dunning/payment đúng đối tượng |
| Document/posting/baseline/due dates | Aging, payment terms, cash forecast |
| Document currency, open amount, local amount | Không mất phần ngoại tệ chưa clear |
| Debit/credit, document type, special G/L nếu có | Phân biệt invoice, credit memo, down payment và khoản đặc biệt |
| Assignment, payment block, payment method nếu cần | Tiếp tục payment/dunning theo trạng thái |
| Clearing status và partial payment history | Chỉ nạp phần **còn mở thực tế**, không phục hồi phần đã clear |
| Tax/original document reference | Phục vụ tra cứu và điều chỉnh; cách quản lý tax không mặc định tái hạch toán thuế từ opening item |

**Không ghi nhận doanh thu/chi phí và thuế một lần nữa chỉ vì nạp open invoice.** Doanh thu/chi phí của hóa đơn trước T0 đã nằm trong số dư/lãi lỗ từ nguồn theo chính sách. Open AR/AP cần giữ **quyền đòi nợ/nghĩa vụ trả còn tồn**, có bút toán đối ứng migration phù hợp và không tạo doanh thu/expense giả tại go-live.

Nếu một khoản invoice **100 USD** đã thanh toán **40 USD trước T0**, open amount là **60 USD** theo nguồn sau clearing. Cần xác minh local currency open equivalent và chênh tỷ giá do phần thanh toán đã xử lý ở nguồn, không tải lại 100 USD nguyên gốc.

### 5.4. Asset Accounting opening

Với fixed assets, đối chiếu:

1. **Asset master**: asset class, company code, capitalization date, useful life, depreciation key và depreciation area.
2. **Giá trị gốc**: acquisition/production cost, chuyển tăng/giảm và accumulated depreciation tại T0.
3. **Giá trị còn lại**: net book value theo từng depreciation area/ledger.
4. **Tài khoản tổng hợp**: asset subledger ↔ G/L balance, phân biệt acquisition, accumulated depreciation và asset under construction khi áp dụng.
5. **Chạy kỳ tiếp theo**: khấu hao dự kiến sau go-live không bị tính lại phần thời gian đã khấu hao ở hệ thống cũ.

Không tạo một asset master rỗng rồi chỉ post **net value** nếu kế toán cần bảo toàn **nguyên giá, khấu hao lũy kế và lịch sử cần cho phương pháp khấu hao**.

### 5.5. Inventory opening

Mỗi dòng tồn kho tối thiểu nên có:

`Material + plant + storage location + batch/serial nếu quản lý + stock type + quantity + base UoM + valuation area + currency + stock value`.

Các trạng thái **unrestricted**, **quality inspection**, **blocked** hoặc special stock cần được phân loại đúng; không mặc định mọi tồn đều khả dụng. Nếu sử dụng WM/EWM, còn cần phương án **bin/HU/warehouse task** theo kiến trúc kho.

Cần đối chiếu **hai chiều**:

- **Số lượng:** tồn theo material/plant/storage location/batch/stock type và hàng đã kiểm kê tại T0.
- **Giá trị:** inventory valuation theo valuation area/material, price control, moving average/standard price, stock G/L và các chênh lệch theo chính sách.

Một số hệ thống dùng movement type như **561** trong một số quy trình initial stock upload, nhưng **không coi 561 hoặc một mã movement type cụ thể là bắt buộc hay đủ cho mọi trường hợp S/4HANA**. Phải xác minh **migration method** và bút toán đối ứng của inventory posting; nếu tồn đầu kỳ đã tạo bút toán kho thì không ghi thêm cùng số tiền vào stock G/L bằng một opening journal độc lập.

## 6. Chứng từ mở: giữ lại đúng phần nghiệp vụ chưa thực hiện

### 6.1. Open Purchase Orders và GR/IR

Tại T0, một PO có thể đã **GR một phần**, **IR một phần**, đã trả một phần hoặc có chênh lệch giá. Vì vậy cần phân biệt:

- **Ordered quantity:** lượng gốc của PO.
- **Net received quantity:** lượng GR sau trả hàng/reversal phù hợp.
- **Remaining deliverable quantity:** lượng còn phải nhận hoặc trạng thái closed/delivery completed theo nghiệp vụ, không chỉ phép trừ cơ học nếu đã đóng item.
- **Invoiced quantity/value:** lượng và trị giá đã xác nhận hóa đơn.
- **GR/IR open balance:** phần chênh giữa việc nhận hàng/dịch vụ và xác nhận invoice, theo ghi sổ thực tế.
- **Commitment/remaining PO value:** cam kết có thể còn hiệu lực; không tự là AP liability.

**Không bảo đảm có thể dùng PO mới chỉ chứa remaining quantity để invoice tiếp phần GR cũ.** Với **GR-based invoice verification**, việc không mang đúng tham chiếu GR/history có thể khiến hệ thống không hỗ trợ invoice còn lại theo cách người dùng mong đợi. Cần thiết kế riêng phương án mở GR/IR và invoice chưa nhận, đối chiếu với Purchase-to-Pay lead.

### 6.2. Open Sales Orders, deliveries, returns

Mỗi dòng open SO cần xác định:

| Trường | Nội dung quan trọng |
| --- | --- |
| Sales area, document/item, customer/BP | Đúng nơi tiếp nhận công việc bán hàng |
| Order quantity, delivered, billed, returned | Tách tình trạng giao, hóa đơn và trả hàng |
| Remaining delivery/billing quantity | Quy tắc theo status và document flow thực, không chỉ phép trừ |
| Pricing conditions, currency, tax classification | Giá/thuế có thể thay đổi theo ngày hiệu lực hoặc cấu hình |
| Schedule lines, confirmed quantity/ATP | Tiếp tục cam kết giao hàng sau go-live |
| Credit block, delivery block, approval | Tránh tự động phát hàng chưa được phê duyệt |
| Down payment/open AR liên quan | Không tạo một khoản AR hoặc invoice mới từ số đã ghi sổ ở nguồn |

**Open SO không tự sinh opening AR.** Chỉ các khoản đã billing và chưa thu mới là open AR theo trạng thái FI. Nếu delivery đã **PGI** trước T0 nhưng billing chưa làm, có thể cần phương án cutover riêng cho **open billing** và mối quan hệ giá vốn/hàng tồn; không được nhập hàng lại hay chạy PGI lần hai.

### 6.3. Open production orders, cost objects và WIP

Với PP, CO và PS, cần quyết định rõ:

- **Production order status**, release, confirmations đã thực hiện, component GI, GR thành phẩm, reservations và lượng còn phải làm.
- **WIP/open costs** tại T0, giá trị order hiện có và cách kế thừa hoặc khởi tạo lại order trong SAP.
- **BOM/routing/production version** dùng cho lượng còn thực hiện; tránh tái tiêu hao các component đã xuất trước T0.
- **Project/WBS/internal order** đang mở và các commitments/actual costs cần tiếp tục theo dõi.
- **Settlement, variance, results analysis** và kỳ kế toán dùng để xử lý WIP/CO cuối kỳ.

**Không sao chép toàn bộ order history dưới dạng actual postings mới nếu số chi phí đó đã được đưa vào số dư/WIP đầu kỳ.** Một đơn sản xuất đã xuất vật tư 70% và mới GR 30% cần kế hoạch carryover theo trạng thái thực, không giả lập như order chưa sản xuất.

### 6.4. Chứng từ mở khác cần lưu ý

Một danh mục cutover đầy đủ có thể còn gồm: **unreconciled bank items**, customer/vendor down payments, payment in transit, blocked invoices, returns, transfer stock in transit, service entry sheets chưa acceptance, consignments, stock in quality inspection, maintenance/service orders, intercompany payables/receivables và các đơn hàng chưa hoàn tất logistics. Chọn nhóm áp dụng theo phạm vi dự án, không mặc định nạp mọi loại đối tượng khi nghiệp vụ không sử dụng.

## 7. Thiết kế luồng cutover và thứ tự nạp

```mermaid
flowchart TD
    A["Chốt scope, cutover date, owner, mapping"] --> B["Trích xuất thử và chuẩn hóa master"]
    B --> C["Nạp master: BP, G/L, material, CO, assets..."]
    C --> D["Master validation + simulation"]
    D --> E["Chốt dữ liệu nguồn tại T0 và kiểm soát delta"]
    E --> F["Nạp FI opening / AR-AP open items / assets"]
    E --> G["Nạp inventory theo material-plant-batch-stock type"]
    F --> H["Nạp open PO, SO, PP/PS theo phụ thuộc"]
    G --> H
    H --> I["Reconcile quantity + FI/CO + document status"]
    I --> J{"Go/No-Go gate"}
    J -->|No-Go| K["Dừng, xử lý sai lệch, đánh giá phương án fallback"]
    J -->|Go| L["Mở nghiệp vụ, smoke test, hypercare"]
```

**Sơ đồ chỉ mang tính khái niệm.** Một số migration object phải tải theo thứ tự riêng (ví dụ account assignment reference trước một chứng từ). Kế hoạch chi tiết cần có **dependency matrix**, thời lượng và người phụ trách từng bước, nhưng không được tiến tới nạp open documents khi master cần thiết chưa đạt chất lượng.

### 7.1. Các bước cutover thực hiện được

**Bước 1 — Chuẩn bị dữ liệu trước freeze.** Làm sạch source, thống nhất mapping, loại trùng BP/material, chốt fiscal/account determination và chuẩn bị kịch bản nạp thử.

**Bước 2 — Mock load / rehearsal.** Thực hiện ít nhất một lần với dữ liệu đại diện: đo thời gian, số rejected, các bước thủ công và reconciliation. Khi quy mô lớn hoặc có nhiều phụ thuộc, nên có vòng thử bổ sung theo kế hoạch dự án.

**Bước 3 — Freeze và snapshot.** Ghi mốc T0, hệ thống/timezone, trạng thái posting; cấm hoặc kiểm soát những giao dịch sẽ làm biến đổi snapshot; duyệt danh sách ngoại lệ.

**Bước 4 — Final extract và delta.** Xuất dữ liệu đúng nguồn, batch ID, record counts, control totals và checksum nếu dùng. Không đổi logic mapping trong final load mà không đánh giá ảnh hưởng và phê duyệt lại.

**Bước 5 — Nạp master và dữ liệu giao dịch theo dependency.** Duy trì log đối tượng thành công/bị từ chối; không bỏ qua lỗi chỉ vì tỷ lệ success cao. Nạp sổ phụ và tồn kho có kiểm soát giá trị.

**Bước 6 — Reconciliation và business validation.** Đối chiếu từng nhóm nguồn–đích, kiểm chứng một số open documents có thể tiếp tục nghiệp vụ, rồi ký biên bản theo owner.

**Bước 7 — Go/no-go.** Chỉ mở giao dịch mới khi tất cả điều kiện quan trọng được duyệt: số dư, dữ liệu chủ, tồn kho, open documents, access, interface, batch jobs và khả năng hoạt động tối thiểu.

**Bước 8 — Hypercare.** Theo dõi giao dịch đầu tiên trong SAP (first PO GR, invoice, payment, delivery PGI, billing, GI và stock count); đối chiếu việc tiếp tục xử lý open items, xử lý các lỗi dữ liệu phát hiện sau go-live bằng chứng từ và quyền hạn phù hợp.

### 7.2. Bảng cutover checklist ở cấp task

| Task | Đầu vào | Đầu ra/bằng chứng | Người xác nhận |
| --- | --- | --- | --- |
| T0 approval | Ngày, freeze, exception rules | Biên bản cut-off | Business lead + Finance |
| Master load | Clean master files/mapping | Created object IDs, rejected list, counts | Functional owners |
| Opening TB | Trial balance đã khóa | FI balances, account reconciliation | Finance |
| Open AR/AP | Items chưa clear | Open item lists theo BP/currency/aging | AR/AP lead |
| Asset migration | Asset register và FI values | Asset subledger và FI reconciliation | Fixed Asset lead |
| Inventory | Stock count, valuation | Material stock theo type/batch và FI stock G/L | Warehouse + Finance |
| Open procurement | PO/history/GRIR snapshot | Remaining PO + GR/IR control | MM + AP |
| Open sales | SO/delivery/billing snapshot | Remaining sales flow và AR control | SD + AR |
| Open production | Order/confirmation/WIP snapshot | Remaining operations, stock reservations, WIP/CO proof | PP + CO |
| Go/no-go | Signed reconciliations, UAT | Quyết định go/no-go và danh sách ngoại lệ | Steering/business owner |
| Hypercare | First-live transaction list | Smoke test, issue log, resolution evidence | Functional leads |

## 8. Ví dụ A — Cân đối opening balance liên phân hệ

### 8.1. Bộ số liệu giả lập tại ngày T0

Công ty mẫu `C100`, sổ kế toán thử bằng **VND**, số dư chốt ngày **31/12/2026** như sau; các số được trình bày **đồng nhất VND**, không có ngoại tệ hoặc thuế trong phép đối chiếu ban đầu.

| Tài khoản/nhóm số dư | Nợ (tài sản) hoặc Có (nguồn vốn) | Giá trị |
| --- | --- | ---: |
| Tiền gửi ngân hàng | Nợ | **180.000.000 VND** |
| Hàng tồn kho | Nợ | **120.000.000 VND** |
| Phải thu khách hàng (AR) | Nợ | **50.000.000 VND** |
| Tài sản cố định – nguyên giá | Nợ | **100.000.000 VND** |
| Hao mòn lũy kế | Có, giảm giá trị tài sản | **10.000.000 VND** |
| Phải trả nhà cung cấp (AP) | Có | **70.000.000 VND** |
| Nợ phải trả khác, gồm GR/IR | Có | **30.000.000 VND** |
| Vốn chủ sở hữu/nguồn vốn | Có | **340.000.000 VND** |

Kiểm tra tổng Nợ và Có theo bút toán:

- **Tổng Nợ** = `180 + 120 + 50 + 100 = 450 triệu VND`.
- **Tổng Có** = `10 + 70 + 30 + 340 = 450 triệu VND`.
- **Tổng tài sản thuần** = `180 + 120 + 50 + (100 − 10) = 440 triệu VND`.
- **Nợ phải trả + vốn chủ** = `70 + 30 + 340 = 440 triệu VND`.

**Số dư đúng trên từng G/L chưa đủ;** phải chứng minh bằng sổ phụ: AR 50m theo từng khách, AP 70m theo từng nhà cung cấp, tồn kho 120m theo vật tư, asset gross/accumulated 100m/10m. Nếu migration object tự tạo FI postings cho những nguồn này, không nạp **lại** toàn bộ 450m bằng một opening journal gây trùng.

### 8.2. Kiểm tra các sổ phụ

**Open AR:**

| Customer | Open balance |
| --- | ---: |
| `BP-C01` | **30.000.000 VND** |
| `BP-C02` | **20.000.000 VND** |
| **Tổng** | **50.000.000 VND** |

**Open AP:**

| Supplier | Open balance |
| --- | ---: |
| `BP-V01` | **45.000.000 VND** |
| `BP-V02` | **25.000.000 VND** |
| **Tổng** | **70.000.000 VND** |

**Tồn kho:** hai vật tư, không cộng số lượng vật lý của các material như một chỉ tiêu đồng nhất không có định nghĩa.

| Material | Quantity | Unit value | Stock value |
| --- | ---: | ---: | ---: |
| `MAT-A` | **400 EA** | **200.000 VND/EA** | **80.000.000 VND** |
| `MAT-B` | **100 EA** | **400.000 VND/EA** | **40.000.000 VND** |
| **Tổng giá trị** | Theo material | | **120.000.000 VND** |

Với hệ thống thực, stock value có thể theo **valuation area, stock type, batch valuation, price control** và actual costing; công thức lượng × đơn giá chỉ là bộ số giả lập thuận tiện. Nếu `MAT-A` bị batch-managed, tổng **400 EA** còn phải khớp các batch và storage locations.

**Tài sản:** `gross 100.000.000 − accumulated depreciation 10.000.000 = net book value 90.000.000 VND`. Asset register và FI G/L của cùng depreciation area/ledger phải đối chiếu được.

**Nợ khác 30m** trong giả định gồm **GR/IR 2.000.000 VND** và **other liabilities 28.000.000 VND**, cần có phân rã line items và account mapping rõ ràng; tổng 30m không được dùng để che một khoản GR/IR chưa xử lý.

### 8.3. Lỗi đếm trùng minh họa

Giả sử sau khi nạp open AR items **50m VND** và đối ứng migration đã ghi nhận đủ vào reconciliation account, một người dùng tiếp tục nạp **opening G/L AR 50m** như journal thường. Khi đó số dư AR báo cáo ở FI có nguy cơ thành **100m VND**, trong khi danh sách open items chỉ có 50m hoặc không thể post trực tiếp vào reconciliation account. Cần dừng và kiểm tra thiết kế migration; không sửa danh sách AR thành 100m chỉ để khớp tài khoản tổng hợp.

Tương tự, nếu nạp initial inventory đúng **120m** có material/FI postings, rồi thêm journal Nợ inventory 120m lần nữa, stock G/L có thể thành **240m** trong khi material stock value chỉ **120m**. Tùy cấu hình, bút toán G/L thủ công có thể bị chặn; đây vẫn là **mẫu lỗi thiết kế phải ngăn**, không phải cách “cân sổ”.

## 9. Ví dụ B — Cutover PO, GR/IR và invoice còn mở

**Ca độc lập**, sử dụng cùng ký hiệu material `MAT-A` để minh họa nhưng **không cộng thêm vào số dư ví dụ A**; giao dịch bên dưới đã phản ánh trong các số dư A khi nêu rõ.

Một PO legacy đặt **100 EA** `MAT-A` với giá **200.000 VND/EA**, không thuế/price difference trong bài. Tại T0:

- Đã **goods receipt 60 EA**, trị giá **12.000.000 VND** (hàng đã nằm trong inventory balance tại T0).
- Đã **invoice 50 EA**, trị giá **10.000.000 VND** và ghi vào AP theo kết quả legacy, trong phạm vi số dư nguồn.
- **PO còn chưa nhận 40 EA**; nếu item chưa bị delivery completed/closed.
- **GR chưa được invoice 10 EA** theo lượng và giá giả định, tương ứng **GR/IR còn 2.000.000 VND** nếu các bút toán thực tế và account clearing khớp giả định.
- Không có return, reversal, exchange difference hoặc tax.

| Kiểm tra | Phép tính | Kết quả |
| --- | --- | ---: |
| PO gốc | 100 × 200.000 | **20.000.000 VND** |
| Đã GR | 60 × 200.000 | **12.000.000 VND** |
| Còn chưa GR | (100 − 60) × 200.000 | **8.000.000 VND** |
| Đã invoice | 50 × 200.000 | **10.000.000 VND** |
| GR chưa invoice | (60 − 50) × 200.000 | **2.000.000 VND** |

**Thiết kế cutover đúng cần bảo đảm hai nghĩa vụ khác nhau**: còn nhận hàng **40 EA** và còn xử lý invoice cho phần GR cũ **10 EA**. Nếu chỉ tạo PO mới cho **40 EA** mà không thiết kế cách invoice 10 EA đã nhận trước go-live, doanh nghiệp có thể bị vướng GR-based invoice verification, GR/IR clearing hoặc matching. Cách xử lý lịch sử GR/IR và open invoice phải được duyệt với MM/AP lead, tùy migration object và quy trình hạch toán.

**Sai lầm cần tránh:** tải lại goods receipt **60 EA** trong SAP rồi mới nạp opening inventory **120m**. Khi đó 60 EA đã nằm trong lượng tồn tại T0 sẽ bị tính lần nữa. Tương tự, không tạo lại AP **10m** nếu AP đó đã hiện diện trong open AP package.

## 10. Ví dụ C — Chuyển sales order còn giao

**Ca độc lập với các phép cộng ở ví dụ A/B.** Một sales order legacy có tổng **30 EA** sản phẩm `FG-01`. Trước T0 đã giao và billing **12 EA**; giả định không có trả hàng hoặc reversal. SO vẫn còn **18 EA** cần giao.

`Remaining delivery quantity = 30 − 12 = 18 EA`.

| Nhóm | Quantity | Tình trạng chuyển đổi |
| --- | ---: | --- |
| Ordered | **30 EA** | Thông tin tham chiếu gốc |
| Delivered/billed trước T0 | **12 EA** | Đã xử lý ở legacy; AR nếu chưa thu nằm trong open AR package |
| Chưa giao | **18 EA** | Cần tiếp tục theo open SO/schedule lines ở SAP |
| Chưa billing cho phần đã giao | **0 EA** | Trong giả định đã billing đủ 12 EA |

Nếu người dùng tạo lại full SO 30 EA mà không có conversion of delivered quantity/document flow, SAP có thể cho phép giao thêm **30 EA** thay vì 18 EA. Ngược lại, chuyển đúng 18 EA nhưng dùng **pricing conditions** của ngày mới không giống cam kết gốc cũng có thể sai hợp đồng. Đối chiếu **số lượng còn lại, điều kiện giá/tax, ATP, delivery block và credit status** trước khi cho phép giao tiếp.

Với thực tế SO đã giao một phần nhưng **chưa billing**, phải thiết kế nhóm **open billing** riêng, không nhét phần chưa ghi công nợ vào open AR như thể đã invoice.

## 11. Kiểm chứng source-to-target và tránh sai lệch

### 11.1. Bảng reconciliation tối thiểu

| Nhóm | Phép đối chiếu | Khóa truy xuất |
| --- | --- | --- |
| Master BP | Số lượng hợp lệ, không trùng, đúng tổ chức/role | Legacy BP ID → SAP BP ID + company/sales/purchasing org |
| Material | Đúng base UoM, valuation, plant và status | Legacy material → SAP material/plant |
| G/L trial balance | Nợ/Có theo account/ledger/currency, tổng nguồn = tổng SAP sau bridge | Company code + FY/period + G/L + currency type |
| Open AR/AP | Sum open items theo BP/currency/aging = reconciliation G/L | BP, legacy invoice/item, currency, posting/due date |
| Assets | Gross, accumulated depreciation, NBV theo asset/area = FI | Asset ID + company + depreciation area |
| Stock | Quantity theo material/batch/stock type và value theo valuation | Material + plant + storage loc + batch/stock type |
| PO | Open remaining qty/value, GR/IR và lịch sử theo giải pháp | PO/item + goods receipt/invoice reference |
| SO | Open delivery/billing qty, pricing và status | SO/item + delivery/billing reference |
| Production | Component GI, order/WIP cost, remaining confirmation/GR | Order/operation/material |
| Interface/batch | Số bản ghi extract/accepted/rejected, delta/reload | Source batch ID, target object ID, run ID |

Các trường cần chuẩn hóa **UoM**, **currency type**, **posting period**, **valuation basis** và **sign** trước khi tính delta. Không được dùng tổng record counts như bằng chứng duy nhất: 100% dòng thành công vẫn có thể là **mapping sai tài khoản, sai đối tượng hoặc nạp trùng**.

### 11.2. Cầu nối tài chính (financial bridge)

Một biên bản đối chiếu nên có cột:

`Legacy closing balance at T0 → Adjustments được duyệt → Target opening amount → SAP actual posting → Difference`.

Nếu có các tài khoản tạm của migration, mô tả rõ **debit/credit flows**, giá trị đã clearing và khoản còn treo. Mục tiêu không phải “mọi migration clearing account bằng 0 ngay mọi thời điểm” khi có một quy trình còn dở, mà là **không còn số dư không giải trình hoặc không có chủ trách nhiệm tại mốc nghiệm thu**.

### 11.3. Tính delta và reversal

Đối với dữ liệu có thay đổi sau một lần mock extract:

- Mỗi bản ghi cần **business key** nguồn (ví dụ invoice/item), trạng thái, last-updated hoặc change sequence và batch ID nếu áp dụng.
- Nếu dùng **replacement**, cần xác nhận dữ liệu phiên bản cũ được thay thế đúng phạm vi, không tồn tại hai bản active.
- Nếu dùng **incremental/delta**, chỉ nạp thay đổi chưa xử lý, có khả năng nhận diện **cancellation/reversal**.
- Nếu một chứng từ đã nạp nhưng cần sửa, sử dụng phương án được hỗ trợ và phê duyệt; không “xóa bảng” để nạp lại.
- Cần kiểm soát **idempotency**: chạy lại cùng batch không được sinh thêm một open item/stock quantity có giá trị lần hai.

**Quan hệ 1–nhiều:** một PO có nhiều GR/IR, một invoice có nhiều item, một asset có nhiều depreciation areas. Nếu join nguồn không đúng cấp, số tiền có thể nhân đôi dù mỗi file riêng đều đúng.

## 12. Kế hoạch mock cutover, go/no-go và fallback

### 12.1. Mock cutover

Một vòng diễn tập nên hoàn thành **đầy đủ chuỗi**, không chỉ thử import:

1. Chốt **scope** và bộ dữ liệu đại diện: các loại BP, material, asset, open PO/SO, open AR/AP, GR/IR, nhiều currency, nhiều batch/stock types và các ca lỗi.
2. Lập **cutover runbook** có thứ tự, owner, preconditions, expected outputs, checkpoints và đường escalation.
3. Trích xuất theo thời điểm cố định; log record counts, control totals và phiên bản mapping.
4. Nạp đúng thứ tự; ghi số thành công, bị từ chối, thời gian và tác động khi retry.
5. Chạy source-to-target reconciliation; phân loại discrepancy theo **blocker/major/minor** dựa trên tiêu chí được duyệt.
6. Kiểm chứng **first transactions** sau migration: post GR open PO, create invoice, clear open AP, sales delivery/billing, GI inventory, asset depreciation và báo cáo FI/CO.
7. Thử **rollback/fallback bằng quy trình an toàn**: biết khi nào dừng, giữ hệ thống cũ ở trạng thái nào, dữ liệu đã ghi trong SAP phải xử lý thế nào; tuyệt đối không dựa vào khái niệm “chạy ngược migration” khi chưa có phương án hỗ trợ.
8. Đóng lỗi, cập nhật runbook và ký kết quả diễn tập.

### 12.2. Go/no-go decision

| Gate | Tiêu chí nghiệm thu ví dụ | Người duyệt |
| --- | --- | --- |
| **Master readiness** | Không còn master thiết yếu thiếu mapping hoặc bị khóa sai | Process owner/MDM |
| **FI balance** | TB nguồn–đích bằng nhau sau bridge, chênh vượt tolerance = 0 | Finance lead |
| **Subledgers** | AR/AP/assets khớp G/L ở các tài khoản/quy tắc liên quan | AR/AP/Asset Accounting |
| **Inventory** | Quantity và valuation đạt theo từng material/plant/stock type, không có chênh chưa giải thích | Warehouse + Finance |
| **Open documents** | PO/SO/production/project có thể tiếp tục đúng lượng/trạng thái, không tạo lại số đã xử lý | MM/SD/PP/PS |
| **Integration** | First-live P2P/O2C/production sample và FI/CO posting đạt | Functional leads |
| **Technical readiness** | Interfaces, jobs, user access, monitoring, restore/fallback được kiểm | IT/Operations |
| **Exceptions** | Lỗi tồn có owner, workaround, impact và phê duyệt theo ngưỡng cho phép | Steering/business |

Các tiêu chí **không phải** tỷ lệ 99% thành công chung chung. Một khoản open AP lớn của khách hàng/nhà cung cấp quan trọng bị thiếu có thể khiến **no-go** dù 99,9% số dòng đã nạp. Ngược lại, một lỗi danh mục không ảnh hưởng nghiệp vụ có thể nằm trong ngoại lệ được duyệt, miễn đáp ứng policy dự án.

### 12.3. Hypercare và quyết định sau go-live

Sau mở hệ thống, theo dõi ít nhất:

- Số lượng/value GR từ PO mở và invoice/GRIR matching.
- AR/AP clearing, aging và các đợt thanh toán đầu tiên.
- Tồn kho, pick/PGI, stock type, batch/serial và tài khoản kho.
- Sales order → delivery → billing → FI AR; credit check và pricing.
- Production order → component GI → confirmation → GR → CO actual.
- Asset depreciation sau opening; reconciliation asset ↔ FI.
- Reversals/corrections của chứng từ bị phát hiện sai và impact theo kỳ.

**Không có quyền chỉnh lịch sử legacy hoặc dữ liệu đã post trên SAP theo ý muốn.** Sau go-live, các sai lệch cần được xử lý bằng chứng từ điều chỉnh, reclassification, reversal và workflow được cho phép; lưu liên kết với legacy key và incident.

## 13. Các sai lệch thường gặp khi chuyển đổi và hướng điều tra

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Open AR total trên SAP gấp đôi nguồn | Đã nạp cả item chi tiết lẫn G/L reconciliation một lần nữa | So FI postings, migration clearing, AR item list |
| AP balance đúng nhưng không thể thanh toán | Thiếu open item attributes, BP role/payment method, sai clearing status | Kiểm tra open items, BP/company code và payment run |
| Inventory quantity khớp, G/L stock sai | Thiếu/nhân đôi valuation posting, valuation area/price control khác | So material values, FI journal và opening method |
| Stock total đúng nhưng picking không chạy | Sai storage location, stock type, batch/serial, WM/EWM bin | So tồn theo từng trạng thái và warehouse records |
| PO migrated có thể GR lại toàn bộ | Chuyển original quantity thay vì residual/status, history không hợp lệ | So ordered, net GR, remaining qty và delivery completed |
| Invoice của GR trước T0 không matching | Chỉ nạp PO residual, thiếu xử lý GR/IR/open GR reference | So PO history, GR-based IV và kế hoạch bridge |
| SO đã giao trước go-live được giao lại | Không chuyển đúng status/remaining quantity | So delivery/billing history và open schedule lines |
| Fixed asset NBV đúng nhưng khấu hao kỳ sau sai | Thiếu acquisition date, useful life, accumulated depreciation, areas | So asset master/value/depreciation simulation |
| Order PP có WIP sai | Nạp lại actual component GI đã bao gồm trong WIP/stock | So order history, WIP và GI/confirmation |
| GL debit/credit cân nhưng tài khoản sai | Mapping legacy G/L → SAP G/L sai | So theo account, không chỉ net TB |
| Open item ngoại tệ không clearing đúng | Chỉ nạp local amount, bỏ document currency/open amount | So currency, rate, assignment, clearing date |
| Hai file cuối nguồn không đối chiếu được | Cut-off khác timestamp/timezone, giao dịch sau snapshot | Xác định T0, freeze/delta và posting log |
| Nạp lại batch tạo 2 lần invoice | Thiếu idempotency/key kiểm soát | So legacy reference + item, target ID, batch history |
| Master tạo thành công nhưng PO lỗi | Thiếu purchasing/plant view, BP role, tax/account determination | Kiểm tra master theo tổ chức và lỗi validation |
| Report đúng lượng nhưng sai valuation | Không phân biệt stock loại không định giá, special stock, Material Ledger | Kiểm tra stock type, valuation rules, FI |
| Tồn kho + open PO tạo sai giá trị | Cộng commitment PO với stock inventory thành tài sản | Tách value của hàng đã nhận, chưa nhận và AP/GRIR |
| Nạp assets và FI nhiều lần | Migration asset values tự hạch toán, thêm manual G/L asset | So asset subledger ↔ G/L theo account/area |
| Không thể rollback về legacy như dự tính | Đã phát sinh giao dịch live không có kịch bản xử lý | Xem fallback runbook và quyết định kinh doanh được duyệt |

**Phân loại sai lệch theo nguyên nhân:** **data quality**, **source timing**, **mapping**, **load mechanism**, **configuration**, **authorization**, **posting/valuation** hoặc **reporting**. Phải lưu bằng chứng nguồn và đích trước khi quyết định sửa ở tầng nào.

## 14. Bộ kịch bản UAT cho cutover

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **U01 — BP hợp lệ** | Nạp customer/supplier với role và company-code data | Open AR/AP gán đúng BP, có thể clearing |
| **U02 — Duplicate BP** | Hai legacy IDs cùng một pháp nhân theo chính sách mapping | Không tạo trùng không kiểm soát, có log quyết định |
| **U03 — Material thiếu view** | Material có basic data nhưng thiếu plant/accounting | Chặn/báo lỗi trước inventory/open PO |
| **U04 — UoM BOX/EA** | Dòng stock có alternative UoM | Chuyển đúng base UoM theo material |
| **U05 — Master bị khóa** | Cost center/WBS/material có status không hợp lệ | Chặn hoặc xử lý theo kế hoạch, không post sai |
| **U06 — G/L opening** | Nạp TB C100 giả lập | Debit = credit = 450m VND |
| **U07 — Open AR** | 30m + 20m theo 2 BP | AR subledger = 50m VND, không ghi lại doanh thu |
| **U08 — Open AP** | 45m + 25m theo 2 BP | AP subledger = 70m VND, không ghi lại expense |
| **U09 — Prevent double GL** | Thử lặp tổng AR/AP G/L sau chi tiết | Không tạo số dư gấp đôi |
| **U10 — Asset opening** | Gross 100m, accum dep 10m | NBV 90m và FI/AA khớp |
| **U11 — Inventory values** | MAT-A 400 EA × 200k, MAT-B 100 EA × 400k | Inventory value 120m VND |
| **U12 — Batch/stock type** | Tồn chia quality/blocked/unrestricted | Quantity theo từng loại không tự về unrestricted |
| **U13 — Inventory double posting** | Stock đã được ghi qua migration, thử thêm G/L | Kiểm soát ngăn hoặc phát hiện trùng 120m |
| **U14 — PO partial GR** | Ordered 100 EA, GR 60 EA | Remaining PO 40 EA, không GR lại 60 |
| **U15 — GR/IR open** | GR 60, invoice 50, unit price 200k | Bridge GR/IR 2m VND, có phương án invoice tiếp |
| **U16 — SO partial delivery** | Ordered 30 EA, delivered/billed 12 | Remaining delivery 18 EA, không PGI/billing lại 12 |
| **U17 — Invoice chưa billing** | Delivery đã PGI trước T0, billing chưa làm | Có hướng xử lý open billing riêng, không ghi nhầm AR |
| **U18 — Open production** | Order đã GI/confirmation một phần | Không phát lại component đã tiêu hao, WIP/CO hợp lý |
| **U19 — Currency open item** | Invoice USD còn một phần chưa clear | Document/local amount và clearing status chính xác |
| **U20 — Cutoff delta** | Một invoice mới xuất hiện sau snapshot theo kế hoạch delta | Được nhận đúng một lần, có audit batch |
| **U21 — Retry/idempotency** | Chạy lại đúng batch open items | Không tạo duplicate SAP documents |
| **U22 — Source status mismatch** | Legacy PO đã closed trước T0 nhưng file cũ còn open | Không nạp sai PO mở, có reject/exception log |
| **U23 — Posting period** | Opening/migration posting ở kỳ bị khóa | Tuân thủ posting controls, không tự đổi kỳ |
| **U24 — First P2P flow** | GR PO mở rồi invoice và clearing | MM–FI/AP và GR/IR hoạt động theo thiết kế |
| **U25 — First O2C flow** | Giao 18 EA SO mở, billing và AR | Không trùng giao 12 EA trước T0, FI-AR đúng |
| **U26 — First production flow** | GI, confirmation, GR sau go-live | Stock và CO/PP đúng, không lặp WIP cũ |
| **U27 — Wrong G/L mapping** | Legacy G/L có 5m VND map nhầm tài khoản | Báo lỗi theo account dù TB tổng vẫn cân |
| **U28 — Asset depreciation** | Chạy kỳ đầu sau opening | Không khấu hao lại các kỳ legacy |
| **U29 — User access** | User không có quyền posting cutover | Phân quyền đúng, có log và phê duyệt thay đổi |
| **U30 — Go/no-go drill** | Một critical mismatch chưa có xử lý | Quyết định no-go/escalation đúng tiêu chí |

Biên bản UAT nên lưu **legacy key, SAP key, company/plant, source batch, target object type, original/converted amount, currency/UoM, ngày, trạng thái, source/target totals, screenshot/log, expected/actual, exception owner, sign-off**. Chỉ ghi **Pass** khi có bằng chứng đúng nghiệp vụ, không phải chỉ thành công về mặt kỹ thuật.

## 15. Checklist chốt cutover và câu hỏi tự kiểm tra

### 15.1. Checklist trước mở nghiệp vụ

- [ ] Thời điểm **T0**, freeze, delta strategy và timezone đã được chốt, có người phê duyệt.
- [ ] Có bảng mapping legacy→SAP cho BP, material, G/L, cost objects, asset, tổ chức và UoM.
- [ ] Master có đầy đủ role/view theo tổ chức, hiệu lực và trạng thái; không có key trùng mơ hồ.
- [ ] Opening TB chốt và đối chiếu **debit = credit** theo company, ledger, currency type.
- [ ] AR/AP open items khớp reconciliation G/L; giữ đủ due date/currency/status để clearing.
- [ ] Asset gross, accumulated depreciation, NBV và khấu hao kỳ đầu khớp AA/FI.
- [ ] Stock khớp **quantity theo material/plant/batch/stock type** và **value theo valuation/G/L**.
- [ ] Không ghi trùng stock/AR/AP/asset vì đồng thời nạp sổ phụ và manual GL balances.
- [ ] Open PO có phần còn nhận, GR/IR còn xử lý và giải pháp cho GR-based invoice verification.
- [ ] Open SO phân biệt delivered/billed/remaining; không tự ghi AR từ SO chưa billing.
- [ ] Open production/WIP/projects có đúng status, remaining work, cost object và phương án settlement.
- [ ] Load log, exception list, delta/idempotency controls và source–target reconciliation đã được ký duyệt.
- [ ] Smoke tests FI/MM/SD/PP và batch/interface sẵn sàng; runbook, rollback/fallback và hypercare đã chốt.
- [ ] Mọi critical mismatch đã giải quyết hoặc có quyết định **no-go**; không bỏ qua để kịp lịch.

### 15.2. Câu hỏi tự kiểm tra

1. Tại sao nạp **open AR item 50 triệu VND** không đồng nghĩa phải ghi thêm doanh thu 50 triệu VND tại ngày go-live?
2. Trong ví dụ cân đối, vì sao **tổng Nợ/Có 450 triệu** nhưng **tài sản thuần 440 triệu VND**?
3. PO 100 EA, đã GR 60 và invoice 50: những con số **40 EA**, **10 EA** và **2 triệu VND** phản ánh các nghĩa vụ khác nhau thế nào?
4. Vì sao chuyển đúng **40 EA remaining PO** vẫn chưa chắc xử lý được invoice cho **10 EA GR trước cutover**?
5. SO đã giao/billing 12 trên 30 EA: điều gì có thể sai nếu nạp lại order với open quantity 30 EA?
6. Tại sao stock material có quantity khớp nhưng G/L tồn kho vẫn có thể lệch 120 triệu VND?
7. Tại sao phải kiểm tra **stock type/batch/serial** thay vì chỉ tổng lượng tồn kho của một vật tư?
8. Khi bản nạp lần hai tạo lại cùng hóa đơn, cần kiểm soát **business key, batch ID, status/reversal** ra sao?

**Điểm cốt lõi:** một cutover SAP thành công là khi **dữ liệu chủ sẵn sàng, số dư đầu kỳ khớp nguồn, chứng từ mở tiếp tục được từ đúng trạng thái, và không một phát sinh kinh tế nào bị nạp hai lần hoặc bỏ sót**. SAP Functional phải kết nối **FI/CO, MM, SD, PP và logistics** bằng bằng chứng ở cấp vật tư, đối tác, chứng từ và bút toán, rồi nghiệm thu theo cut-off, đối chiếu và khả năng vận hành thực tế.
