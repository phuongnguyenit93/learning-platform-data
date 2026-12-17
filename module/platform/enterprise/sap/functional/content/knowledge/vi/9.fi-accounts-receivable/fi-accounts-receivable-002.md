# Liên kết billing SD với khoản phải thu và reconciliation account

Billing document của SD mô tả số tiền lập hóa đơn cho nghiệp vụ bán hàng. Khoản phải thu trong FI ghi nhận số tiền khách hàng còn nợ. Reconciliation account là tài khoản G/L tổng hợp tác động của sổ phụ customer. Ba đối tượng liên quan, nhưng không phải ba khoản doanh thu hoặc ba nghĩa vụ độc lập.

Muốn kiểm chứng một hóa đơn bán hàng, cần đi được chuỗi: **tài liệu nguồn → billing → journal entry → customer item → tài khoản tổng hợp**, đồng thời xác nhận đúng đối tác và company code. Một PDF invoice hoặc số billing đã có chưa đủ chứng minh khoản phải thu đã được ghi.

Bài học tập trung vào bán chịu qua SD và FI-AR thông thường. Cash sales, payment card, invoice list, FI-CA, intercompany hoặc quy trình ghi nhận doanh thu chuyên biệt cần được xác định theo thiết kế riêng; không suy mọi billing document đều tạo cùng loại khoản phải thu.

Sau khi học, bạn có thể:

- Truy từ billing SD đến chứng từ FI và khoản mục customer.
- Xác định vai trò payer, sold-to, bill-to và ship-to trong phạm vi kế toán.
- Phân biệt xác định tài khoản doanh thu với reconciliation account.
- Kiểm tra trạng thái chuyển kế toán, số tiền, ngày/kỳ và liên kết chứng từ.
- Chẩn đoán lỗi billing đã tạo nhưng chưa có AR.
- Đối chiếu thu tiền, credit memo và số dư còn lại mà không ghi trùng.

## 1. Năm đối tượng cần phân biệt

| Đối tượng | Vai trò | Không nên suy diễn |
|---|---|---|
| Sales order | Ghi nhận yêu cầu bán và điều kiện nghiệp vụ | Tự có khoản phải thu FI ngay khi lưu |
| Delivery/goods issue | Theo dõi giao hàng và tác động xuất kho phù hợp | Đã có invoice hoặc AR chỉ vì xuất hàng |
| SD billing document | Xác định giá trị billing, đối tác và tham chiếu nguồn | Đã post FI chỉ vì có số hoặc bản in |
| FI journal entry/customer item | Ghi nhận phải thu và các dòng đối ứng kế toán | Số document phải giống số billing |
| Reconciliation account | Tổng hợp số liệu từ sổ phụ customer lên G/L | Phải nhập thêm một bút toán để cập nhật |

Trong tuyến bán chịu thông thường của bài, billing liên quan kế toán được post/release để tạo journal entry. SAP cho phép xử lý chuyển billing sang FI bằng các ứng dụng billing phù hợp; thành công cần có journal entry và trạng thái post tương ứng. [SAP Help: Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).

Một nhật ký bán hàng cần lưu nhiều định danh:

```text
Sales order/item
→ Delivery/item và goods issue
→ Billing document/item
→ FI company code + fiscal year + journal entry + item
→ Customer và reconciliation account thực tế
```

Không thay liên kết bằng phép so hai số document. Một số billing khác số FI là điều bình thường; đối chiếu bằng document flow, related documents hoặc reference phù hợp trong hệ thống.

## 2. Đối tác nào trở thành tài khoản phải thu?

### 2.1. Bốn vai trò thương mại không luôn là một mã

| Vai trò | Câu hỏi nghiệp vụ |
|---|---|
| Sold-to party | Ai đặt mua? |
| Ship-to party | Giao cho ai/địa điểm nào? |
| Bill-to party | Hóa đơn gửi cho ai? |
| Payer | Ai chịu trách nhiệm thanh toán theo quan hệ bán hàng? |

Trong một thiết kế phổ biến, payer được chuyển sang FI làm customer. Tuy nhiên, cấu hình Branch/Head Office và quan hệ trung tâm/chi nhánh có thể thay cách chuyển partner. Do đó, phải kiểm tra đối tượng thực tế trên billing và dòng FI, không tuyên bố mọi tình huống luôn ghi vào sold-to hoặc luôn vào payer không có ngoại lệ. [SAP Help: Forwarding Billing Data to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9da51938e0a54f708ebda0b1f44aff05/9c70b6535fe6b74ce10000000a174cb4.html).

Ví dụ, bộ phận mua của khách đặt hàng, kho của khách nhận hàng, trung tâm kế toán nhận invoice và công ty mẹ trả tiền. Nếu tìm AR theo mã ship-to, người dùng có thể không thấy khoản nợ dù FI đã ghi đúng customer được thiết kế.

### 2.2. Đọc mapping BP và customer

Trong S/4HANA, business partner quản lý các vai trò. FI Customer FLCU00 chứa dữ liệu kế toán theo company code; Customer FLCU01 chứa dữ liệu SD theo sales area. Có sales area data không thay phần company code cần cho FI. [SAP Learning: Business Partners](https://learning.sap.com/courses/configuring-master-data-in-sap-s-4hana-cloud-private-edition-retail/business-partners-3).

Khi kiểm tra một payer:

- Ghi BP ID và customer account tương ứng, không giả định hai ID luôn giống.
- Xác nhận dữ liệu kế toán ở đúng company code của billing.
- Đọc reconciliation account được gán và điều kiện tài khoản.
- Kiểm tra khóa ghi sổ và các dữ liệu bắt buộc liên quan.
- Đọc quan hệ head office/branch hoặc quy tắc partner có áp dụng không.
- Giữ các vai trò partner của billing để giải thích vì sao FI dùng customer đó.

Không tạo customer mới hoặc đổi payer chỉ để vượt lỗi thiếu company code data khi chưa có quyết định nghiệp vụ.

### 2.3. Vai trò đúng nhưng company code sai vẫn là lỗi

Một payer có thể hợp lệ tại C100 nhưng chưa được chuẩn bị tại C200. Billing thuộc đơn vị khác không tự dùng được dữ liệu C100.

Kiểm tra quan hệ sales organization/company code và company code thực tế của chứng từ kế toán. Plant tham gia luồng hàng cũng cần đúng quan hệ tổ chức, nhưng không dùng plant thay company code khi tra khoản phải thu.

Trong luồng intercompany, còn có billing và nghĩa vụ giữa các pháp nhân khác; phạm vi bài này không gộp những khoản đó vào invoice khách cuối.

## 3. Hai đường xác định tài khoản khác nhau

### 3.1. Customer item và reconciliation account

Với FI-AR thông thường, ghi vào customer tạo/cập nhật khoản mục sổ phụ; tài khoản reconciliation tương ứng nhận tác động G/L. Tài khoản này cần được định nghĩa cho loại customer tại company code. Không ghi trực tiếp nó như một dòng G/L độc lập để thay khoản phải thu customer. [SAP Learning: Maintaining G/L Accounts](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/maintaining-general-ledger-g-l-accounts).

Trong thiết kế cơ bản, lấy reconciliation từ dữ liệu kế toán customer. Khi có quy tắc xác định reconciliation khác được cấu hình, cần đọc cả quy tắc và tài khoản thực tế trên chứng từ. SAP hỗ trợ reconciliation account determination linh hoạt cho billing với các điều kiện và prerequisite riêng. [SAP Help: Reconciliation Account Determination](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/bbd655a80d4b4dffb607b391600f58cc.html).

Vì vậy, câu “tài khoản trong FI khác master hiện tại” là một dấu hiệu cần điều tra, chưa tự chứng minh hệ thống sai. Kiểm tra lịch sử master, alternative account và determination đang áp dụng.

### 3.2. Revenue account determination

Dòng doanh thu/giảm trừ có đường xác định riêng. Các tiêu chí có thể gồm chart of accounts, sales organization, account assignment group của payer và material, cùng account key của điều kiện pricing. Lỗi xác định tài khoản có thể chặn việc chuyển billing sang FI. [SAP Help: Revenue Account Determination](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html).

Phân biệt hai thuật ngữ dễ nhầm:

- **Customer account group:** phục vụ phân loại/kiểm soát dữ liệu customer theo thiết kế.
- **Customer account assignment group trong SD:** tham gia xác định tài khoản doanh thu theo điều kiện.

Chúng không đồng nghĩa reconciliation account. Khi sửa dữ liệu, đọc đúng trường được dùng trong phép xác định.

Tài khoản thuế cũng cần cấu hình FI phù hợp. Không coi toàn bộ tài khoản doanh thu, reconciliation và thuế là một bảng ánh xạ duy nhất. [SAP Learning: Setting Up Account Determination](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/setting-up-account-determination_c14cb9c0-c4a9-402e-a02b-9617f02acb9b).

### 3.3. Bảng tách đối tượng cần sửa

| Hiện tượng | Đối tượng kiểm tra ưu tiên |
|---|---|
| FI dùng sai customer | Partner trên billing, Branch/Head Office và mapping |
| Customer đúng nhưng tài khoản AR khác kỳ vọng | Reconciliation master, alternative/determination và lịch sử |
| Không tìm được tài khoản doanh thu | Các tiêu chí và condition record của revenue determination |
| Thuế không xác định được tài khoản | Tax code/tax account và điều kiện FI liên quan |
| Customer chưa có dữ liệu company code | FI Customer/company code segment |
| Không cấp được số FI | Document type/number range và năm tài chính của bút toán |
| Kỳ không cho post | Posting date, fiscal year/period và kỳ mở |

Không đổi reconciliation để chữa lỗi account determination của doanh thu. Không gán tài khoản doanh thu vào customer master để cố có dòng Có.

## 4. Trạng thái billing và bằng chứng AR

### 4.1. Lưu billing khác post accounting

Có thể tồn tại billing đang To be posted hoặc gặp posting error. Nguyên nhân có thể là posting block, pricing, accounting interface, account determination hoặc quyền theo ứng dụng. Trạng thái Completed còn có thể áp dụng với chứng từ không liên quan kế toán như pro forma hoặc trường hợp xử lý theo invoice list; cần đọc ngữ cảnh và journal entry thực tế. [SAP Help: Functional Details — Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?q=pro+forma+invoice+).

Không dùng riêng các bằng chứng sau để xác nhận AR:

- Có PDF invoice.
- Sales order hiển thị đã billed.
- Billing list có số invoice.
- Một trạng thái tổng hợp hiện Completed nhưng chưa kiểm tra loại billing.
- Đã có accounting document của goods issue.

Một ca xác nhận AR cần journal entry của chính billing, đúng customer, company code, số tiền và tài khoản.

### 4.2. Posting date có thể khác billing date

Ngày billing, ngày chứng từ và ngày ghi sổ cần được đọc riêng. Một số quy trình cho phép deviating posting date trước khi post; không mặc định mọi FI đều có cùng ngày với billing. [SAP Help: Change Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/117e8357cb015c08e10000000a441470.html).

Nếu billing ngày 30/09 nhưng FI được ghi kỳ 10 theo điều kiện được duyệt, hai báo cáo theo ngày billing và posting date sẽ khác kỳ. Muốn đánh giá đúng/sai cần xem thiết kế và quyết định kỳ ghi nhận, không ép tổng bằng cách đổi bộ lọc thiếu giải thích.

Payment term và baseline trên khoản customer cũng phải được đọc thực tế. Ngày đến hạn không được suy từ ngày goods issue hoặc ngày gửi PDF.

### 4.3. Không áp một-một cho mọi loại quy trình

Trong ca bán chịu đơn giản, một billing được post có journal entry tương ứng. Các luồng invoice list, split hoặc tổ chức đặc thù cần đọc quan hệ thực tế.

Cần phân biệt:

- **Billing split:** tài liệu nguồn dẫn tới nhiều billing documents do tiêu chí/điều kiện.
- **G/L document splitting:** phân tách dòng theo chiều như profit center/segment trong ledger.
- **Nhiều dòng FI:** các dòng customer, doanh thu, thuế và các thành phần khác của chứng từ.

Nhiều dòng không tự là nhiều hóa đơn hoặc nhiều khoản phải thu. Khi nối dữ liệu, giữ đủ cấp chứng từ/dòng và không cộng cùng một giá trị đầu billing nhiều lần.

## 5. Ca thực hành: hai lần giao, một billing và một payer kế toán

### 5.1. Dữ kiện và giới hạn

Toàn bộ mã sau là giả định học tập, không phải mã cấu hình chuẩn hay kết quả đã chạy SAP. Khi thực hành, thay các nhãn bằng định danh thật của môi trường test và lưu mapping.

```text
Company code: C100
Sales organization/distribution channel/division: O100 / D10 / V00
Plant: P100, quan hệ tổ chức phù hợp thiết kế
Tiền tệ: VND
Ledger đối chiếu: 0L, không có khác biệt ledger trong ca
Ngày chốt: 30/09/2026
```

Ca bán chịu hàng tồn kho được định giá, không thuế, chiết khấu tiền mặt, FX, phí, special G/L, revenue accounting riêng hoặc nghiệp vụ khác. AR đầu ca bằng 0. Tồn đầu 50 chiếc M100 với giá trị 9.000.000; giá vốn 180.000 đồng/chiếc. Không mua thêm hoặc trả lại hàng trong ca.

Các đối tác:

| Vai trò | Dữ kiện của ca |
|---|---|
| Sold-to | BP100/CU100 |
| Ship-to | BP200/CU200 |
| Bill-to và payer | BP900/CU900 |
| Customer FI nhận khoản phải thu | CU900 theo thiết kế đã xác nhận |
| Dữ liệu CU900/C100 | Đầy đủ, reconciliation R_AR, không có gán thay thế |
| Branch/head office | Không có quy tắc làm đổi customer kế toán trong ca |

R_AR là tài khoản reconciliation cho customer ở C100. Các tài khoản REV_GOODS, SALES_DED, COGS, STOCK và B_IN là nhãn tài khoản dùng trong bài, đều hợp lệ theo thiết kế.

PO hoặc mã invoice của các bài khác không liên quan ca này. Không cộng số của các ví dụ khác vào dữ liệu sau.

### 5.2. Chuỗi chứng từ

| Ngày | Nhãn | Sự kiện |
|---|---|---|
| 01/09 | SO100 | Bán 50 chiếc M100, giá 300.000 đồng/chiếc |
| 03/09 | DL100-1 | Giao và post goods issue 30 chiếc |
| 04/09 | DL100-2 | Giao và post goods issue 20 chiếc |
| 05/09 | B100 | Một billing cho cả hai delivery, giá trị 15.000.000 |
| 05/09 | FI-B100 | Billing được post thành công sang FI |
| 10/09 | B-CM100/FI-CM100 | Credit memo SD 1.200.000 do điều chỉnh giá đã duyệt, post FI |
| 20/09 | RC100 | Thu 6.000.000, tham chiếu invoice, xử lý partial payment |
| 30/09 | SNAP100 | Đối chiếu AR và R_AR tại ngày chốt |

Điều kiện kết hợp hai delivery thành một billing đã được xác nhận trong thiết kế test: các tiêu chí liên quan tương thích và không có billing split ngoài dự kiến. Không suy mọi hai delivery cùng customer đều tự gộp được.

Credit memo là **điều chỉnh giá trị thương mại**, không có hoàn hàng vật lý hoặc movement kho. Do đó nó giảm doanh thu thuần/phải thu, không tự làm giảm số lượng đã giao hoặc đảo giá vốn 9 triệu.

RC100 là partial payment, không write-off/residual và chưa clear invoice. Credit memo cũng được giữ mở tới ngày chốt trong ca; liên kết với B100 được xác nhận.

### 5.3. Đề bài trước khi xem kết quả

1. Tính số lượng/giá trị giao, billing và giá vốn.
2. Xác định customer và tài khoản reconciliation nhận khoản phải thu.
3. Liệt kê bút toán của goods issue, billing, credit memo và thu tiền.
4. Tính AR, R_AR, doanh thu thuần và tác động tiền/clearing tại 30/09.
5. Chỉ ra các liên kết phải đọc để chứng minh FI-B100 bắt nguồn từ B100.
6. Giải thích vì sao invoice vẫn open dù đã thu 6 triệu.
7. Nếu B100 chưa post FI vì lỗi doanh thu, số AR từ riêng B100 tại bước đó là bao nhiêu?
8. Nếu người dùng tìm line items theo CU100 và không thấy invoice, cần kiểm tra gì trước khi ghi thêm?

## 6. Tự đối chiếu ca: dòng giá trị và tài khoản

### 6.1. Hai goods issues không phải hai lần lập AR

```text
DL100-1: 30 × 180.000 = 5.400.000 VND
DL100-2: 20 × 180.000 = 3.600.000 VND
Tổng giá vốn = 9.000.000 VND
```

Bút toán trong mô hình hàng có định giá của ca:

| Sự kiện | Nợ | Có | Giá trị |
|---|---|---|---:|
| PGI DL100-1 | COGS | STOCK | 5.400.000 |
| PGI DL100-2 | COGS | STOCK | 3.600.000 |

Sau hai lần PGI, tồn M100 của ca từ 50 chiếc về 0 và giá trị từ 9 triệu về 0. Đã có tác động giá vốn/tồn kho nhưng chưa thể kết luận có AR từ billing nếu billing chưa được post.

Giá bán và giá vốn khác cơ sở:

```text
Giá bán: 300.000/chiếc
Giá vốn: 180.000/chiếc
```

Không đối chiếu 9 triệu giá vốn với 15 triệu phải thu như hai số bắt buộc bằng nhau. Chúng phản ánh hai mặt khác nhau của giao dịch.

### 6.2. Billing B100 tạo khoản phải thu 15 triệu

```text
Số lượng billing = 30 + 20 = 50 chiếc
Giá trị = 50 × 300.000 = 15.000.000 VND
```

Khi B100 post FI thành công theo dữ kiện:

| Dòng nghiệp vụ | Nợ | Có | Giá trị |
|---|---|---|---:|
| Khoản phải thu bán chịu | Customer CU900 / tác động R_AR | REV_GOODS | 15.000.000 |

Dòng Nợ CU900 được phản ánh trên R_AR. Không nhập thêm Nợ R_AR 15 triệu để “cập nhật sổ cái”. Tác động tài chính không phải Nợ CU900 15 cộng Nợ R_AR 15 thành 30 triệu.

CU100 là sold-to và CU200 là ship-to của ca. AR được gán CU900 vì đó là thiết kế partner đã xác nhận. Khi tra theo CU100 không thấy khoản nợ, phải kiểm tra payer/customer kế toán trước khi kết luận billing lỗi.

### 6.3. Credit memo không phải movement trả hàng trong ca

Credit memo B-CM100 giảm nghĩa vụ 1.200.000:

| Nợ | Có | Giá trị |
|---|---|---:|
| SALES_DED | Customer CU900 / tác động R_AR | 1.200.000 |

SALES_DED là tài khoản giảm trừ trong mô hình. Việc tài khoản này được xác định bằng cấu hình nào phải được kiểm tra trong môi trường test; không gán chung vào REV_GOODS chỉ vì cùng giảm doanh thu thuần.

Không có chuyển động kho ở bước này. Số đã giao vẫn 50 chiếc; COGS vẫn 9 triệu; chỉ số tiền thuần bán hàng và AR giảm theo credit memo.

Nếu nghiệp vụ thực tế là hàng trả lại, cần chuỗi return/nhập lại và định giá tương ứng. Không dùng bút toán credit memo của ca điều chỉnh giá này thay toàn bộ quy trình trả hàng.

### 6.4. Thu tiền 6 triệu

RC100 được ghi:

| Nợ | Có | Giá trị |
|---|---|---:|
| B_IN | Customer CU900 / tác động R_AR | 6.000.000 |

B_IN có thể là tài khoản ngân hàng/clearing được thiết kế cho bước thu của ca. Không từ đây suy sao kê ngân hàng đã hoàn tất mọi bước; cần bằng chứng ngân hàng phù hợp nếu mục tiêu xác nhận tiền thực tế.

Partial payment giữ invoice và khoản thu ở trạng thái mở theo phương pháp đã chốt. Credit memo cũng còn mở trong ca:

| Khoản | Chiều AR | Giá trị | Trạng thái tại 30/09 |
|---|---|---:|---|
| FI-B100 | Nợ | 15.000.000 | Open |
| FI-CM100 | Có | 1.200.000 | Open |
| RC100 | Có | 6.000.000 | Open |
| Ròng CU900 | Nợ | 7.800.000 | Phần còn phải thu |

“Invoice open 15 triệu” không có nghĩa khách chưa trả đồng nào. Báo cáo chỉ lấy invoice Nợ sẽ bỏ hai khoản Có tổng 7,2 triệu.

### 6.5. Các số kiểm soát cuối ca

```text
AR CU900 = 15.000.000 − 1.200.000 − 6.000.000
         = Nợ 7.800.000 VND

R_AR của ca = Nợ 7.800.000 VND

Doanh thu thuần = 15.000.000 − 1.200.000
                = 13.800.000 VND

Giá vốn = 9.000.000 VND
Lãi gộp của ca = 13.800.000 − 9.000.000
              = 4.800.000 VND

Tác động thu tại B_IN = Nợ 6.000.000 VND
```

Không lấy số thu 6 triệu làm doanh thu của kỳ; doanh thu và thu tiền có thời điểm/bản chất khác. Không cộng AR và R_AR thành tài sản 15,6 triệu. Khi trình bày, chọn một cấp số tài sản và dùng cấp kia để đối chiếu.

Nếu chỉ xét dòng phát sinh FI đã mô hình hóa:

| Nhóm | Phát sinh Nợ | Phát sinh Có |
|---|---:|---:|
| PGI | 9.000.000 | 9.000.000 |
| Billing | 15.000.000 | 15.000.000 |
| Credit memo | 1.200.000 | 1.200.000 |
| Receipt | 6.000.000 | 6.000.000 |
| Tổng | 31.200.000 | 31.200.000 |

Cân Nợ/Có cần thiết nhưng chưa đủ: ghi nhầm CU100 thay CU900 hoặc sai profit center vẫn có thể cân. Phải kiểm tra nội dung từng dòng.

## 7. Quy trình truy liên kết trên hệ thống

### Bước 1: Cố định billing cần kiểm tra

Ghi billing number, billing type, company code/sales organization, payer, sold-to, bill-to, ngày billing, net/gross/currency và các reference.

Mở item để đọc material, số lượng, pricing và delivery/order tham chiếu. Với B100, chứng minh hai nguồn 30 và 20 được lập đúng một lần; không chỉ nhìn tổng 50 rồi bỏ qua trường hợp 30 bị lặp và 20 thiếu.

### Bước 2: Đọc posting relevance và trạng thái chuyển FI

Xác định billing có liên quan kế toán không, đã post chưa, có block hoặc log lỗi không. Nếu thành công, mở journal entry liên quan thay vì chỉ chụp trạng thái.

Có thể dùng Manage Billing Documents/Change Billing Documents hoặc chức năng được cung cấp trong đúng phiên bản. Các tên app/nút là hướng dẫn theo tài liệu, không bảo đảm mọi vai trò đều có cùng giao diện.

### Bước 3: Đọc chứng từ FI

Ghi đủ company code, fiscal year, số journal entry và dòng. Kiểm tra:

- Customer thực tế.
- Reconciliation account thực tế.
- Doanh thu, giảm trừ, thuế và các dòng bổ sung nếu có.
- Số tiền/currency cùng chiều Nợ/Có.
- Posting date, kỳ và document type.
- Reference/assignment, origin hoặc related document để nối lại billing.
- Profit center/segment và các chiều cần kiểm chứng.

Không chỉ tìm một số document trùng billing. Document type FI được xác định từ thiết kế billing, không mặc định mọi invoice SD đều dùng DR của invoice FI nhập tay.

### Bước 4: Kiểm tra customer line items

Chọn CU900/C100 và đúng key date, status, item type và currency. Đọc khoản Nợ invoice cùng credit memo, receipt và các khoản liên quan.

Nếu không thấy, kiểm tra đúng payer/accounting customer, năm, kỳ, trạng thái và quyền. Một khoản clear sau ngày chốt có thể không còn trong currently open nhưng vẫn thuộc số lịch sử.

### Bước 5: Đối chiếu với R_AR

Dùng số dư của đúng reconciliation account, company code, ledger/phạm vi tương thích, ngày/kỳ và currency.

Nếu R_AR tổng hợp nhiều customer, không so riêng CU900 với toàn tài khoản. Hoặc lấy đủ customer, hoặc khoanh được nhóm chứng từ thuộc ca. Số Nợ 7,8 triệu của ca là phần dùng đối chiếu, không cam kết số dư toàn R_AR của hệ thống thật cũng chỉ có 7,8 triệu.

### Bước 6: Nối lại nguồn và xác nhận

Truy từ FI về B100 rồi về hai delivery/SO100. Kiểm tra số lượng lập hóa đơn, số tiền gross/net, các điều chỉnh và khoản còn lại.

Kết quả đạt phải giải thích được cả “đã giao gì”, “đã billing gì”, “đã ghi AR cho ai” và “còn phải thu bao nhiêu”. Mỗi câu có bằng chứng của đối tượng tương ứng.

## 8. Billing đã có nhưng chưa có AR: điều tra theo trạng thái

### 8.1. Nhánh lỗi độc lập trước FI-B100

Đặt lại ca ở thời điểm B100 đã được tạo nhưng chưa có journal entry tương ứng. Giả sử log post chỉ rõ lỗi không xác định được tài khoản doanh thu.

Dữ kiện này không phải kết quả của ca chính đã thành công. Không cộng invoice thất bại như khoản AR thứ hai.

Tại thời điểm lỗi:

- Hai goods issues đã có tác động COGS/STOCK theo dữ kiện nguồn.
- B100 có giá trị billing 15 triệu nhưng chưa tạo AR từ lần chuyển lỗi.
- Không có thêm phải thu 15 triệu từ B100 cho đến khi bước post thành công.
- Cần kiểm tra số liệu/reporting theo trạng thái: tổng billing đã tạo và tổng AR đã post có thể khác nhau hợp lý.

Đừng ghi một invoice FI thủ công 15 triệu rồi để B100 chờ xử lý. Khi B100 được release thành công sau đó, có thể có hai nghĩa vụ cho cùng nghiệp vụ.

### 8.2. Tìm lỗi xác định doanh thu

Dùng dữ kiện trên chính B100:

1. Company code và chart of accounts đang dùng.
2. Sales organization thực tế.
3. Account assignment group của payer/customer theo dữ liệu billing áp dụng.
4. Account assignment group của material.
5. Account key của điều kiện giá liên quan.
6. Record và tài khoản được tìm thấy hoặc không tìm thấy trong analysis.

Theo tài liệu SAP, có thể dùng account determination analysis từ billing để biết access nào không tìm ra tài khoản. Sửa đúng tổ hợp đã được thiết kế, không thêm một record quá chung chỉ để mọi invoice đi vào một tài khoản mặc định. [Revenue Account Determination](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html).

Sau sửa, kiểm tra tài khoản nguồn/đích và release lại **billing đang tồn tại** bằng chức năng được hỗ trợ. Trước khi thử lại, xác nhận lần trước chưa tạo journal entry thành công dù giao diện bị mất phản hồi.

Kết quả đạt: một liên kết kế toán đúng cho B100 trong nhánh, không có FI thủ công dư và không có billing trùng.

### 8.3. Lỗi dữ liệu customer hoặc reconciliation

Nếu thông báo chỉ ra CU900/C100 thiếu dữ liệu kế toán, kiểm tra phần company code của đúng customer. Đừng bổ sung CU100 chỉ vì đó là người đặt hàng.

Nếu tài khoản gán không phải reconciliation cho customer hoặc không hợp lệ tại C100, sửa đúng dữ liệu theo thiết kế. Không bỏ thuộc tính reconciliation để post trực tiếp dòng G/L thay CU900.

Nếu reconciliation thực tế khác master nhưng có determination hợp lệ, ghi bằng chứng điều kiện và account được xác định. Nếu không có rule giải thích, tiếp tục điều tra trước khi chấp nhận khoản vào tài khoản khác.

### 8.4. Lỗi kỳ, số chứng từ và quyền

Một billing có dữ liệu thương mại đầy đủ vẫn có thể chưa post vì điều kiện FI chưa đáp ứng. Khi log chỉ ra kỳ đóng hoặc thiếu number range, cần đọc posting date/fiscal year/document type thực tế của bước FI.

Không đổi billing date hoặc posting date để vượt lỗi nếu điều đó làm sai kỳ nghiệp vụ. Chọn cách xử lý kỳ/cấu hình được phép và ghi rõ quyết định.

Nếu user thiếu quyền release hoặc đọc journal entry, điều đó khác với việc dữ liệu không tồn tại. Dùng người có quyền phù hợp để xác minh cùng đối tượng và môi trường; không tạo chứng từ mới để tránh kiểm tra quyền.

### 8.5. Pro forma và các tuyến không tạo AR như ca

Pro forma có thể là billing document không liên quan hạch toán trong quy trình được thiết kế. Không cố tạo AR chỉ để mọi billing đều có journal entry.

Cash sales hoặc settlement/payment card có thể có tài khoản đối ứng khác customer thông thường. Bài học tập trung bán chịu; khi tuyến khác, cần viết kỳ vọng kế toán riêng rồi kiểm chứng theo đó.

Điểm kiểm tra đầu tiên là loại nghiệp vụ và accounting relevance, không phải mọi tài liệu có từ “invoice” đều bắt buộc tạo dòng Nợ customer như B100.

## 9. Credit memo và hủy billing giữ liên kết thế nào?

### 9.1. Credit memo có nguồn là một chứng từ giảm nghĩa vụ

B-CM100 phải liên kết được tới quyết định/nguồn giảm giá và billing gốc theo quy trình của ca. Sau khi post, FI-CM100 có customer, reconciliation, amount và reference phù hợp.

Credit memo được ghi chưa đồng nghĩa đã được clear với invoice. Trong ca, hai khoản vẫn mở, nhưng khi tính số dư ròng phải tính cả dòng Có 1,2 triệu.

Tương tự, partial payment không làm invoice gốc tự biến thành dòng 9 triệu trước khi credit memo. SAP phân biệt partial payment giữ các khoản mở với residual item tạo khoản còn lại mới; phải đọc phương pháp thực tế. [SAP Help: Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US).

### 9.2. Hủy billing khác đảo một bút toán G/L độc lập

Nếu B100 bị sai dữ liệu sau khi đã post, xử lý từ quy trình billing có thể tạo cancellation billing và bút toán đối ứng liên quan. Nếu billing gốc chưa từng post, cách xử lý kế toán của cancellation khác với billing đã có journal entry. [SAP Help: Canceling Billing Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html).

Vì vậy:

- Xác định billing gốc đã post và customer item đã có xử lý tiếp chưa.
- Dùng chức năng/quy trình sửa hoặc cancellation thích hợp với nguồn SD.
- Kiểm tra cancellation đã có hoặc có cần post FI theo đúng cách hệ thống xử lý.
- Đối chiếu journal entry gốc, đối ứng và tài liệu billing còn đủ dấu vết.
- Kiểm tra tài liệu nguồn có trở lại trạng thái billable và có nguy cơ lập lại ngoài ý muốn không.

Không chỉ đảo FI bằng một cách riêng rồi để SD giữ trạng thái invoice thành công mà không giải thích. Cũng không coi hủy billing là hủy mọi bước giao hàng hoặc tự thu hồi tiền khách đã trả.

### 9.3. Invoice đã thu tiền hoặc clear cần xử lý chuỗi

Nếu đã có RC100, hủy billing không tự làm khoản tiền 6 triệu biến mất khỏi thực tế. Cần xác định sau điều chỉnh tiền đó được bù sang nghĩa vụ nào, còn credit balance hay phải hoàn theo quy trình.

Nếu có clearing, kiểm tra các điều kiện reset/reverse liên quan đúng loại chứng từ và nguồn. Không đảo khoản thu thật chỉ vì muốn xóa invoice khỏi danh sách; xử lý theo quyết định nghiệp vụ và giữ bằng chứng tiền.

Ca chính dùng điều chỉnh giá bằng credit memo, không hủy B100. Nhánh cancellation phải được kiểm thử độc lập, không cộng thêm tác động đảo vào kết quả AR 7,8 triệu của ca chính.

## 10. Kiểm tra theo các chiều và tránh cộng trùng dữ liệu

### 10.1. Hai đối tác khác nhau vẫn có thể cùng reconciliation

CU900 và customer khác có thể dùng chung R_AR. Tổng R_AR bằng tổng customer thuộc phạm vi, nhưng tổng đúng không chứng minh từng đối tác đúng.

Nếu B100 bị ghi nhầm sang một customer khác cũng dùng R_AR, số G/L vẫn có thể là Nợ 15 triệu. Cần đối chiếu partner và nguồn, không dừng ở tài khoản tổng hợp.

### 10.2. Một dòng customer có thể được split trong G/L view

Khi document splitting được dùng, một dòng phải thu có thể được phân theo profit center/segment và các dòng clearing phù hợp cấu hình. Đây là phân bổ theo ledger, khác việc SD tạo thêm invoice. [SAP Help: Document Splitting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a8aaa72cb39a48528b39b61623c15baa/4911c9cc2a934a18e10000000a42189b.html).

Ví dụ độc lập: customer item Nợ 15 triệu được thể hiện G/L theo PC_A 9 triệu và PC_B 6 triệu. Tổng vẫn 15, không phải AR tăng thêm 15. Đừng cộng entry view 15 với G/L view 9 + 6 thành 30.

Để đối chiếu, tổng hợp về cùng cấp và giữ mapping tới dòng nguồn. Nếu chỉ một PC sai, tổng có thể vẫn khớp; cần kiểm tra thiết kế phân bổ.

### 10.3. File tổng hợp cần khóa đủ và cấp dữ liệu rõ

Khi tạo bảng liên kết:

| Cấp dữ liệu | Khóa/thông tin cần giữ |
|---|---|
| Billing header | Billing ID, company code, currency, partner, giá trị header |
| Billing item | Billing ID/item và nguồn order/delivery/item |
| FI document | Company code/fiscal year/document |
| FI item | Khóa FI cùng item, customer/account, ledger/view phù hợp |
| Clearing/receipt | Chứng từ, trạng thái và quan hệ invoice/payment |
| Hệ thống | Source system/client nếu tổng hợp nhiều nguồn |

Không gắn header amount 15 triệu lên hai delivery items rồi cộng ra 30 triệu. Nếu muốn kiểm tra theo delivery, dùng giá trị phân bổ đúng từ billing items hoặc một quy tắc được xác nhận.

Tương tự, Reference/Assignment hỗ trợ tìm và nối nghiệp vụ nhưng không tự là khóa duy nhất toàn hệ thống. Kiểm tra một số trùng ở các company code/năm hoặc các tài liệu khác nhau.

## 11. Ma trận chẩn đoán

| Triệu chứng | Bằng chứng cần lấy | Hướng xử lý |
|---|---|---|
| Có billing nhưng không thấy AR | Accounting relevance, posting status/log, linked journal entry | Sửa đúng bước post hoặc chọn đúng nguồn |
| Có journal entry nhưng tìm customer không thấy | Payer/sold-to/branch rule, customer FI và bộ lọc | Tra đúng đối tượng trước khi tạo thêm |
| AR đúng số nhưng sai reconciliation | Tài khoản trên chứng từ, master/lịch sử và determination | Xác nhận rule hoặc sửa dữ liệu đúng đối tượng |
| Thiếu tài khoản doanh thu | Account determination analysis với tổ hợp thực tế | Sửa mapping/record được thiết kế |
| Giá trị AR khác net billing | Tax, surcharge/deduction, currency và chỉ tiêu gross/net | Lập cầu nối đúng thành phần |
| Báo cáo SD và FI khác tháng | Billing date so với posting date, kỳ ghi thực tế | Giải thích hoặc sửa kỳ theo quy trình |
| Invoice còn mở dù có receipt | Partial/residual/on-account, credit memo và clearing | Tính số dư ròng và đọc chuỗi khoản mục |
| Số G/L đúng nhưng partner sai | Dòng customer và partner nguồn | Sửa chuỗi nghiệp vụ, không chỉ tài khoản tổng hợp |
| Tổng file gấp đôi | Nối nhiều dòng, header lặp, entry/G/L view gộp | Sửa cấp dữ liệu và phép cộng |
| Hủy billing rồi vẫn còn AR | Cancellation/FI tương ứng, clearing và tiền đã thu | Xử lý đầy đủ chuỗi thay vì tạo đảo tùy ý |
| Gửi lại release sau mất phản hồi | Billing status và journal entry đã tồn tại hay chưa | Đọc kết quả trước khi thử tiếp |

Dựa vào thông báo thật và chứng từ cụ thể. “SD chưa đồng bộ FI” là một mô tả quá rộng nếu chưa chỉ ra billing, đối tượng FI dự kiến, thời điểm và bước thất bại.

Một lỗi có thể có nhiều lớp: revenue mapping thiếu và user không có quyền xem log chẳng hạn. Quyền đọc cần được xử lý để có bằng chứng; nó không tự thay nguyên nhân account determination.

## 12. Bộ kiểm thử từ cấu hình đến kết quả

| Ca | Dữ kiện kiểm thử | Kết quả cần xác nhận |
|---|---|---|
| Billing bán chịu cơ bản | Một payer, company code và số tiền rõ | Customer item và R_AR đúng |
| Sold-to khác payer | CU100 khác CU900 theo thiết kế | FI dùng đúng customer, giải thích được mapping |
| Payer thiếu company code | Nhánh dữ liệu thiếu có kiểm soát | Lỗi đúng phạm vi, chưa tạo AR ngoài dự kiến |
| Revenue mapping thiếu | Nhánh lỗi riêng | Billing có log post; sửa và release đúng một lần |
| Reconciliation khác | Master hoặc rule thay thế được thiết kế | Đúng tài khoản thực tế và nguồn determination |
| Hai delivery một billing | Điều kiện gộp hợp lệ | 30 + 20 = 50, không lặp số lượng/giá trị |
| Credit memo giá trị | Không có movement hoàn hàng | AR và doanh thu thuần giảm; COGS không tự đảo |
| Partial receipt | Thu 6, không write-off | Customer invoice/receipt và số dư còn lại đúng |
| G/L splitting khi áp dụng | Một dòng customer nhiều dòng ledger | Tổng không nhân, chiều tổ chức đúng |
| Cancellation | Tách billing chưa post/đã post | Dấu vết billing và FI tương ứng đúng |
| Kỳ/ngày | Billing date khác posting date có chủ đích | Báo cáo có cầu nối đúng kỳ |
| Gửi lại/thử lại | Sau phản hồi chưa rõ | Không tạo invoice hoặc khoản phải thu trùng |

Một ca không cần thay mọi cấu hình. Chọn đúng nhánh áp dụng, giữ điều kiện ngoài nguyên nhân đang thử và đặt lại dữ liệu giữa ca độc lập.

Điều kiện đóng ca chính:

1. SO/delivery/billing liên kết đúng lượng 50 và giá trị 15 triệu.
2. B100 post FI thành công, có journal entry thực tế.
3. Customer FI là CU900 tại C100, R_AR đúng thiết kế.
4. Credit memo 1,2 triệu và receipt 6 triệu có liên kết đúng, không trùng.
5. AR và R_AR còn Nợ 7,8 triệu cùng phạm vi tại 30/09.
6. Net revenue 13,8 triệu, COGS 9 triệu và lượng tồn đúng dữ kiện.
7. Trạng thái khoản mở phản ánh phương pháp partial đã chọn.
8. Không có invoice FI thủ công hoặc billing lặp ngoài luồng.

## 13. Hồ sơ bằng chứng để bàn giao

```text
Môi trường/release/thời điểm:
Company code và sales area:
Sales order/delivery/item:
Billing document/type/item:
Billing date và posting date FI:
Payer, sold-to, bill-to và accounting customer:
BP/customer mapping:
Posting relevance/status/log:
FI company code/fiscal year/document/item:
Reconciliation account master và thực tế:
Revenue/sales deduction/tax accounts:
Số tiền gross/net, currency và các thành phần:
Credit memo/cancellation/receipt liên quan:
Open/cleared và key date:
Ledger/các chiều tổ chức:
Nguyên nhân đã xác nhận nếu lỗi:
Cách sửa và bằng chứng sau sửa:
```

Một kết luận đủ rõ:

> B100 giá trị 15 triệu đã post vào CU900/C100 qua FI-B100. R_AR phản ánh cùng khoản phải thu. Credit memo 1,2 triệu và receipt 6 triệu đưa số dư còn Nợ 7,8 triệu tại 30/09. CU100 là sold-to nên không có khoản này trong bộ lọc customer của ca; không cần ghi thêm invoice FI.

Nếu mới đọc tài liệu, các số trên là kỳ vọng của ca, không phải kết quả chạy thực tế. Khi đã chạy, điền số chứng từ, phiên bản và thời điểm để người khác có thể mở lại.

## 14. Bài tập tự thực hành

Các bài độc lập, trừ câu nhắc ca B100. Không thuế/FX hoặc nghiệp vụ khác nếu không nêu.

### Bài 1: Billing và số FI

Có billing B200 trị giá 24 triệu. FI journal entry tại C200/năm 2026 mang một số khác B200. Người dùng nói liên kết lỗi vì hai số không giống nhau.

Cần kiểm tra những liên kết nào? Có đủ căn cứ ghi invoice FI mới không?

### Bài 2: Payer khác sold-to

Sold-to CU10, payer CU90; thiết kế xác nhận CU90 là accounting customer, không rule thay thế. Billing đã post 36 triệu vào CU90.

Tìm theo CU10 không thấy khoản nợ. Hệ thống có nhất thiết sai không? Reconciliation cần đọc từ đối tượng nào trong thiết kế cơ bản?

### Bài 3: Tính số dư

Billing đã post Nợ customer 40 triệu, credit memo Có 3 triệu và partial receipt Có 12 triệu cùng mở. Đầu ca zero.

Tính AR ròng và số đối chiếu reconciliation. Nếu invoice vẫn open 40 triệu, có thể nói khách chưa trả gì không?

### Bài 4: Giá vốn khác doanh thu

Bán 20 chiếc giá 500.000/chiếc, giá vốn 320.000/chiếc. Tất cả đã PGI, billing và post FI, chưa thu.

Tính revenue, AR, COGS và gross margin trong giả định không thuế/giảm trừ. Có nên ép AR bằng COGS để “khớp logistics” không?

### Bài 5: Billing không post

Billing B300 giá trị 18 triệu đã tạo. Account determination analysis xác nhận thiếu tài khoản revenue, chưa có journal entry từ B300.

AR phát sinh từ B300 ở bước đó là bao nhiêu? Sau sửa, nên xử lý billing cũ hay lập thêm invoice FI thủ công?

### Bài 6: Tài khoản tổng hợp khác master

Customer master hiện là R1 nhưng chứng từ billing đã post vào R2. Có khả năng determination thay thế được thiết kế.

Cần bằng chứng gì trước khi kết luận sai? Nếu R2 hợp lệ, có phải ghi thêm vào R1 để cân sổ không?

### Bài 7: Nhân dữ liệu

Billing 30 triệu có hai item; customer FI Nợ 30 được split G/L theo PC_A 18 và PC_B 12. File phân tích cộng cả entry customer 30 và hai dòng G/L 18/12 thành 60.

Sai ở đâu? Tổng đúng ở cấp phải thu là bao nhiêu?

### Bài 8: Điều chỉnh giá trong ca B100

B-CM100 giảm 1,2 triệu nhưng không trả hàng. Một người giảm số giao 50 xuống 46 và đảo thêm giá vốn 720.000 vì chia 1,2 triệu cho giá bán 300.000.

Đề có cho phép suy số hàng trả như vậy không? Số lượng, COGS và AR đúng cuối ca là bao nhiêu?

## 15. Đáp án tự đối chiếu

### Bài 1

Kiểm tra document flow/related journal entry, company code/fiscal year/document, nguồn/reference và customer/số tiền. Số billing và số FI không bắt buộc giống nhau. Không tạo thêm invoice chỉ vì khác số; trước hết chứng minh chứng từ hiện có là kết quả post của B200.

### Bài 2

Không nhất thiết sai. Ca đã xác nhận CU90 là accounting customer; cần đọc CU90/company code và reconciliation tương ứng, cùng tài khoản thực tế trên FI. CU10 là sold-to, không phải nơi phải có AR trong thiết kế này.

### Bài 3

```text
AR = Nợ 40 − Có 3 − Có 12 = Nợ 25 triệu
Reconciliation cùng phạm vi = Nợ 25 triệu
```

Partial receipt và credit memo còn mở vẫn làm giảm số dư ròng. Invoice open 40 không chứng minh chưa thu; không trả lời khoản còn phải thu chỉ từ dòng invoice.

### Bài 4

```text
Revenue/AR = 20 × 500.000 = 10.000.000
COGS = 20 × 320.000 = 6.400.000
Gross margin = 10.000.000 − 6.400.000 = 3.600.000 VND
```

AR theo giá bán, COGS theo cơ sở định giá hàng xuất. Không ép hai thước đo bằng nhau; đối chiếu đúng số lượng, tài khoản và liên kết nguồn.

### Bài 5

Chưa có AR từ B300 ở bước đã xác nhận chưa post. Sửa đúng mapping rồi release billing hiện có, đọc lại journal entry và kiểm tra không có lần post thành công trước đó. Không tạo invoice FI thủ công song song làm phát sinh kép khi B300 được post sau.

### Bài 6

Đọc rule/procedure, các tiêu chí của billing, record account determination, prerequisite alternative reconciliation và tài khoản thực tế; kiểm tra lịch sử master nếu liên quan. R2 hợp lệ theo thiết kế không cần bút toán thêm vào R1. Ghi thêm có thể làm sai số dư và phá đối chiếu sổ phụ.

### Bài 7

Entry view và G/L view là hai góc nhìn của cùng 30 triệu. Tổng G/L split 18 + 12 = 30; không cộng thêm entry customer 30. Nếu nối file, giữ quan hệ một-nhiều và tổng hợp về cùng cấp.

### Bài 8

Không. Đề xác định điều chỉnh giá trị, không hoàn hàng. Không thể suy 4 chiếc trả từ phép chia rồi tạo movement/đảo giá vốn. Lượng đã giao vẫn 50, tồn cuối 0 trong ca; COGS 9 triệu; AR cuối Nợ 7,8 triệu sau credit memo và receipt.

## 16. Phiếu kiểm tra trước khi xác nhận liên kết đúng

- Billing có thuộc loại liên quan kế toán của ca không?
- Có journal entry thực tế từ chính billing hay chỉ mới có số/PDF?
- Customer FI là ai, và quan hệ payer/sold-to/branch có được giải thích không?
- BP/customer có đủ dữ liệu đúng company code chưa?
- Reconciliation thực tế có nguồn master/determination hợp lệ không?
- Revenue, deduction và tax có được kiểm tra bằng đường xác định phù hợp không?
- Số billing và số FI đã được nối bằng khóa/tham chiếu đúng chưa?
- Posting date, kỳ, currency và ledger có cùng phạm vi báo cáo chưa?
- PGI/COGS có bị nhầm với billing/revenue/AR không?
- Credit memo, cancellation và receipt có giữ đủ liên kết và dấu vết không?
- Số dư ròng có tính các khoản Có mở, không cộng trùng AR với G/L chưa?
- Kết quả có phân biệt kỳ vọng tài liệu với bằng chứng thực sự đã chạy không?

Liên kết SD–FI được xác nhận khi số tiền, đối tác và các tài khoản đều truy được về cùng nghiệp vụ. Chuỗi chứng từ này giúp nhóm xử lý lỗi ở đúng lớp và tránh biến một billing chưa hoàn tất thành hai khoản phải thu.
