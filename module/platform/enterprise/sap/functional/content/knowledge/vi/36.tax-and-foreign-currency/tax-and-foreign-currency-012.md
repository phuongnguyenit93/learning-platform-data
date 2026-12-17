# Đối chiếu phiên bản yêu cầu địa phương với chức năng SAP và phần do nhà cung cấp hóa đơn đảm nhiệm

## 1. Mục tiêu và ranh giới bài học

Khi doanh nghiệp dùng SAP để bán hàng, mua hàng và hạch toán thuế, quy trình hóa đơn có thể đi qua **nhiều phiên bản thay đổi độc lập**: văn bản/yêu cầu áp dụng tại địa phương, phiên bản chức năng chuẩn hoặc bản địa hóa SAP, cấu hình của doanh nghiệp, phiên bản kết nối API và dịch vụ của **nhà cung cấp hóa đơn điện tử**. Một hóa đơn có thể ghi nhận đúng doanh thu, công nợ và thuế trong SAP FI nhưng bị dịch vụ hóa đơn từ chối vì thiếu trường bắt buộc; ngược lại, thông báo “gửi thành công” từ nhà cung cấp dịch vụ không chứng minh chứng từ kế toán trong SAP đúng.

Bài thuộc chương **Thuế và ngoại tệ** của module **SAP_FUNCTIONAL**. Trọng tâm là cấu hình và kiểm chứng quy trình liên phân hệ FI, SD, MM, quản lý dữ liệu chủ, ngoại tệ và giao tiếp dịch vụ hóa đơn. Sau bài học, người học có thể:

1. Lập **ma trận truy vết từng yêu cầu địa phương** đến nguồn pháp lý, ngày hiệu lực, owner, chức năng SAP, dữ liệu nguồn và phần việc nhà cung cấp hóa đơn.
2. Phân biệt **phiên bản yêu cầu nghiệp vụ**, **phiên bản SAP/localization**, **phiên bản mapping/kết nối** và **trạng thái của từng hóa đơn**.
3. Chỉ ra hệ thống nào chịu trách nhiệm tạo giá trị thuế, tỷ giá, số tiền, thông tin người mua, phát hành/ký/gửi và lưu phản hồi.
4. Đối chiếu **document currency**, **company-code/local currency**, **tax/reporting currency** và quy tắc làm tròn trong một ca hóa đơn ngoại tệ giả lập.
5. Chẩn đoán lỗi lệch phiên bản, mapping, tỷ giá, xử lý trùng, thất bại tiếp nhận và cutoff; chuẩn bị bằng chứng cho kiểm thử và chuyển đổi phiên bản.

**Giới hạn quan trọng:** bài không tuyên bố nội dung, mức thuế, biểu mẫu, thời hạn phát hành, tiêu chí ký số hay trạng thái cấp mã của một quy định pháp luật cụ thể đang có hiệu lực tại Việt Nam. Các phiên bản pháp lý và yêu cầu trường dữ liệu trong phần thực hành là **mô hình giả định có nhãn rõ ràng**. Khi triển khai thực tế tại Việt Nam hoặc quốc gia khác, bộ phận thuế/pháp chế phải kiểm văn bản gốc, hiệu lực, quy định chuyển tiếp, hướng dẫn của cơ quan có thẩm quyền và hợp đồng với đơn vị cung cấp dịch vụ trước khi chấp thuận giải pháp. Phần mềm hoặc nhà cung cấp xác nhận “hỗ trợ quy định” cũng chưa thay thế phê duyệt tuân thủ của doanh nghiệp.

## 2. Vì sao phải đối chiếu theo nhiều phiên bản?

### 2.1. Bốn khái niệm version thường bị nhầm

| Loại phiên bản | Nội dung xác định | Ví dụ mã minh họa | Ai xác nhận |
|---|---|---|---|
| **Yêu cầu địa phương** | Yêu cầu pháp lý/thuế, loại chứng từ, điều kiện áp dụng, ngày hiệu lực, giai đoạn chuyển tiếp | `LOCAL-REQ-2026-11` | Tax/Legal owner |
| **Chức năng SAP** | Sản phẩm/release, gói localization, SAP Note/legal change, khả năng chuẩn, cấu hình tax code, form, extension | `SAP-FUNC-R4` | SAP functional + basis/IT |
| **Kết nối dịch vụ hóa đơn** | API schema, mapping, validation, chữ ký, đường truyền, quy tắc xử lý phản hồi và idempotency | `EINV-MAP-2.0` | Integration team + provider |
| **Phiên bản dữ liệu chứng từ** | Dữ liệu snapshot từng invoice, lần gửi, trạng thái, external reference, phiên bản schema đã dùng | `INV-001 / attempt-2` | Chủ nghiệp vụ + vận hành tích hợp |

Phiên bản SAP mới nhất **không tự chứng minh** mọi yêu cầu địa phương đã đáp ứng. Một chức năng SAP có thể hỗ trợ lưu tax code nhưng mapping sang XML/JSON hóa đơn chưa có trường mới; hoặc API provider đã nâng cấp nhưng chứng từ SAP đang lấy dữ liệu chủ người mua lỗi thời. Cần đối chiếu khả năng thực tế của **đúng hệ thống đang vận hành**, không dùng tên thương mại “compliant” để thay cho từng tiêu chí.

### 2.2. Sáu câu hỏi cho một yêu cầu

Với mỗi yêu cầu `REQ-ID`, kiểm đủ:

1. **Nguồn và hiệu lực:** yêu cầu nằm ở tài liệu/văn bản nào, bản nào, hiệu lực từ ngày nào, áp dụng cho loại giao dịch/người nộp thuế nào, có ngoại lệ/chuyển tiếp không?
2. **Sự kiện chọn version:** dựa trên ngày phát hành hóa đơn, ngày giao hàng, ngày hạch toán hay mốc pháp lý khác? Không tự chọn `posting date` nếu luật quy định sự kiện khác.
3. **Dữ liệu gốc:** trường được nhập ở customer/vendor master, business partner, SD billing, FI journal, tax code hay hệ thống ngoài?
4. **Xử lý của SAP:** SAP tính thuế/tỷ giá, kiểm dữ liệu, sinh chứng từ, tạo payload hay chỉ xuất dữ liệu gốc? Chức năng có thực sự bật trong tenant và company code liên quan không?
5. **Xử lý của provider:** đơn vị hóa đơn biến đổi schema, ký, phát hành, chuyển đến cơ quan có thẩm quyền, lưu trữ, trả phản hồi nào? Hợp đồng và giải pháp tích hợp quy định trách nhiệm ra sao?
6. **Bằng chứng nghiệm thu:** ai chịu trách nhiệm phê duyệt rule, có test case pass/fail, payload, response, document link, log/đối soát và kế hoạch xử lý lỗi không?

## 3. Bản đồ trách nhiệm từ giao dịch SAP đến hóa đơn điện tử

### 3.1. Phân tách việc làm theo chức năng, không theo tên ứng dụng

| Giai đoạn | SAP FI/SD/MM hoặc dữ liệu chủ | Integration layer | Nhà cung cấp hóa đơn | Tax/Compliance/Business owner |
|---|---|---|---|---|
| Xác định giao dịch nguồn | Sales billing, FI invoice, credit memo, hoặc chứng từ mua hàng theo quy trình | Nhận sự kiện/document ID | Không tự định nghĩa giao dịch kinh tế gốc | Quyết định loại hóa đơn, thời điểm và trường hợp ngoại lệ |
| Xác định đối tượng mua/bán | BP, customer/vendor, địa chỉ, mã định danh, công ty, item/material/service | Ánh xạ và kiểm trường | Kiểm schema; có thể hiển thị/chuẩn hóa theo hợp đồng | Xác nhận dữ liệu chủ và trường pháp lý bắt buộc |
| Tính tiền/thuế | Giá, số lượng, tax code, tiền tệ chứng từ, local currency, tax basis theo thiết kế | Chuyển **giá trị đã phê duyệt** và metadata tính toán | Có thể kiểm chéo, định dạng hoặc tính theo rule được thống nhất | Duyệt căn cứ thuế, rate, rounding và reconciliation |
| Phát hành/ký/gửi | Trigger phát hành, trạng thái nguồn, liên kết chứng từ kế toán | Định tuyến, hàng đợi, retry, kiểm idempotency | Sinh tài liệu hóa đơn, ký/gửi, nhận phản hồi theo phân công thực tế | Duyệt quy trình ký, ủy quyền, thời hạn và trách nhiệm pháp lý |
| Phản hồi và lưu vết | Lưu external ID, trạng thái nghiệp vụ, tham chiếu FI/SD | Nhận callback, tương quan request/response | Trả status, signed document, receipt/authority reference nếu có | Xác nhận thế nào là hợp lệ; xử lý rejected, cancelled, adjusted |
| Điều chỉnh/hủy/thay thế | Chứng từ chỉnh sửa FI/SD/MM tương ứng | Chống tạo trùng; đồng bộ quan hệ original/replacement | Phát hành loại chứng từ điều chỉnh theo tính năng và quy định | Duyệt lý do, chứng cứ và cách xử lý theo luật hiệu lực |

**Không mặc định provider luôn là bên ký hoặc luôn lưu trữ thay doanh nghiệp.** Dịch vụ có thể chỉ truyền nhận, lưu bản thể hiện, hoặc thực hiện thêm các bước theo ủy quyền/hợp đồng. Doanh nghiệp cần chỉ rõ ai có nghĩa vụ kiểm tính đúng đắn của nội dung, ai nắm khóa ký, ai lưu bản gốc, ai nộp/báo cáo và thời hạn lưu trữ thực tế.

### 3.2. Ba mốc trạng thái phải tách riêng

Trong ví dụ minh họa, trạng thái tích hợp được quy ước:

```text
SAP_POSTED
  -> READY_TO_SEND
  -> SENT_TO_PROVIDER
  -> PROVIDER_ACCEPTED
  -> AUTHORITY_ACCEPTED
  -> BUSINESS_RECONCILED

Các nhánh lỗi ví dụ:
  PROVIDER_REJECTED
  AUTHORITY_REJECTED
  TIMEOUT / UNKNOWN (phải truy vấn trạng thái trước khi gửi lại)
```

Tên trạng thái trên **là nhãn nghiệp vụ đề xuất trong bài**, không phải danh sách trạng thái mặc định của SAP hay bất kỳ cơ quan thuế nào. Với một loại hóa đơn/quốc gia cụ thể có thể không tồn tại bước “authority accepted”, có thể áp dụng cơ chế báo cáo sau phát hành hoặc nhận mã theo điều kiện khác. Khi dùng thật, ánh xạ trạng thái provider và phản hồi cơ quan có thẩm quyền vào mô hình có kiểm soát.

**`PROVIDER_ACCEPTED` không đồng nghĩa `AUTHORITY_ACCEPTED`, và cả hai không chứng minh doanh thu/thuế trong FI đã đúng.** Tương tự, `SAP_POSTED` không chứng minh hóa đơn điện tử được phát hành hợp lệ; cần điều kiện kết thúc được tax owner định nghĩa.

```mermaid
flowchart TD
    A[Chủ yêu cầu địa phương + ngày hiệu lực] --> B[Ma trận REQ-ID và phê duyệt]
    B --> C[SAP: chứng từ FI/SD/MM, BP, tax code, tỷ giá]
    C --> D[Payload đã đối chiếu + version schema]
    D --> E[Integration queue, message ID, idempotency]
    E --> F[Provider: validation, ký/phát hành/gửi theo hợp đồng]
    F --> G[Provider response, signed invoice, external ID]
    G --> H{Trạng thái pháp lý đủ điều kiện?}
    H -- Chưa --> I[Điều tra lỗi, truy vấn và xử lý an toàn]
    I --> E
    H -- Đủ --> J[Reconcile chứng từ SAP - hóa đơn - phản hồi]
    J --> K[Lưu dấu vết, báo cáo, đối soát định kỳ]
```

## 4. Lập ma trận đối chiếu yêu cầu địa phương với SAP và provider

### 4.1. Bộ yêu cầu phiên bản mô phỏng

Để tách bài toán **version** khỏi việc suy đoán luật hiện hành, giả định doanh nghiệp triển khai tại **địa phương minh họa `LOCAL-X`** với hai phiên bản **nội bộ phục vụ bài tập**:

| Version | Hiệu lực giả định | Yêu cầu nội bộ dùng để kiểm thử | Tình trạng |
|---|---|---|---|
| `LOCAL-REQ-V1` | 01/10/2026–31/10/2026 | Invoice có buyer ID, item net, tax amount, currency; không yêu cầu trường `buyerIdType` trong payload | Bộ rule cũ của bài |
| `LOCAL-REQ-V2` | Từ 01/11/2026 | Các trường V1 **và thêm** `buyerIdType`, `taxReportingCurrency` trong payload; có bằng chứng trạng thái phát hành được liên kết | Bộ rule mới của bài |

**Đây là giả định đào tạo, không phải mô tả việc pháp luật Việt Nam thay đổi vào 01/11/2026.** Trong triển khai thật, ngay cả khái niệm “hiệu lực từ ngày” phải được gắn với sự kiện pháp lý và quy định chuyển tiếp cụ thể. Trường `buyerIdType`/`taxReportingCurrency` là tên giả lập của interface nội bộ để làm rõ tác động mapping.

Hệ thống đã được chuẩn bị như sau:

| Thành phần | Phiên bản và khả năng mô phỏng |
|---|---|
| Tài liệu yêu cầu được tax owner phê duyệt | `LOCAL-REQ-V2` có hiệu lực cho invoice issue date từ 01/11/2026 |
| SAP `S4-FIN-PRD` | Chức năng `SAP-FUNC-R4`: lưu buyer ID, buyer ID type, document currency, tax reporting currency, tax basis, tax amount |
| SAP company code `1000` | Tax code và tỷ giá dùng cho case phải được kiểm cấu hình, không suy từ tên phiên bản chức năng |
| Provider `EINV-SERVICE` | Mapping `EINV-MAP-2.0` nhận hai trường mới; mapping `EINV-MAP-1.0` **không** truyền chúng |
| Tích hợp | Queue/callback phải ghi `legalVersion`, `mappingVersion`, SAP doc key, message ID và kết quả trả về |

### 4.2. Ví dụ ma trận yêu cầu–thực thi–kiểm thử

| REQ-ID | Yêu cầu minh họa | Nguồn SAP / owner | Phần do provider xử lý | Điều kiện pass |
|---|---|---|---|---|
| `R-01` | Chọn V2 theo **issue date** trong bài | SD/FI document date, issue trigger; Tax owner xác nhận | Mapping schema 2.0 theo version hợp lệ | Hóa đơn ngày 20/11 dùng `LOCAL-REQ-V2` |
| `R-02` | Có `buyerIdType` | BP/customer master và validation trong SAP | Truyền trường từ payload, không gán mặc định sai | Payload và bản phát hành cùng buyer ID/type |
| `R-03` | Có `taxReportingCurrency` | SAP tax/FX configuration | Truyền mã tiền theo schema, không tự suy từ display currency | Mã tiền đúng rule, đối chiếu amount |
| `R-04` | Tax basis, rate, tax amount có thể giải thích | FI/SD pricing, tax code, currency conversion | Kiểm schema và số tiền; xử lý làm tròn theo hợp đồng | FI–payload–signed invoice khớp chính sách làm tròn |
| `R-05` | Có tham chiếu phát hành và phản hồi | SAP document key, integration queue | External invoice ID, response và trạng thái theo dịch vụ | Truy ngược được từng chứng từ đến response cuối |
| `R-06` | Không xuất trùng khi timeout/retry | SAP chỉ định ID duy nhất; IT tích hợp kiểm idempotency | Tôn trọng idempotency hoặc hỗ trợ query by business key | Một nghiệp vụ hợp lệ chỉ có số hóa đơn phát hành đúng quy trình |
| `R-07` | Điều chỉnh, thay thế hoặc hủy giữ liên kết chứng từ gốc | SD/FI document flow, lý do điều chỉnh | Phát hành loại chứng từ tiếp theo được hỗ trợ | Giữ original reference, không xóa dấu vết |

Mỗi dòng triển khai thật phải có **trích dẫn tài liệu pháp lý có hiệu lực, ngày kiểm, định nghĩa dữ liệu, bằng chứng test, người phê duyệt và trạng thái gap**. Nếu yêu cầu chưa có trong SAP chuẩn, ghi rõ lựa chọn đã đánh giá: cấu hình, SAP localization/Note, extension, provider transformation hay thay đổi quy trình. **“Provider làm” không hợp lệ nếu provider không sở hữu nguồn dữ liệu hoặc không có trách nhiệm hợp đồng để sửa sai nội dung.**

### 4.3. Cấu trúc một bản ghi truy vết đủ audit

```text
Requirement ID: R-03
Jurisdiction: LOCAL-X (training simulation)
Legal requirement version: LOCAL-REQ-V2
Effective date / triggering event: 01/11/2026 / invoice issue date
Applicability: Company code 1000, loại invoice trong kịch bản
Business owner: Tax / Compliance
SAP source: FI/SD tax currency and approved currency conversion
SAP implementation: SAP-FUNC-R4 + company-specific configuration
Integration field: taxReportingCurrency
Provider schema: EINV-MAP-2.0
Validation: payload, signed invoice, FI values, response reference
Test case ID: TC-FX-01
Gap / owner / target date / approval: [ghi theo bằng chứng thực]
```

## 5. Ca thực hành ngoại tệ có thể tính kiểm chứng độc lập

### 5.1. Dữ liệu giao dịch chuẩn

Doanh nghiệp giả định được phép lập chứng từ cho một giao dịch bán trong **USD** và cần thể hiện giá trị đối chiếu/thuế báo cáo trong **VND** theo bộ quy tắc **`LOCAL-X` mô phỏng**. Trong thực tế, tính được phép ghi giá và lập hóa đơn ngoại tệ, cách xác định tỷ giá tính thuế, thời điểm tỷ giá, loại hàng và mức thuế phải được pháp chế/thuế xác nhận riêng. **Không áp dụng số liệu dưới đây như một mẫu hóa đơn thực tế theo pháp luật Việt Nam.**

| Trường | Giá trị giả lập |
|---|---|
| Company code / local currency | `1000` / `VND` |
| Customer / buyer ID / type | `CUST-250` / `BUY-0098` / `TAX_ID` |
| SAP FI/SD billing document | `9000000120` / fiscal year `2026` |
| Customer invoice reference | `INV-LOCALX-0120` |
| Invoice issue date | `20/11/2026` |
| Transaction / document currency | `USD` |
| Net invoice | **1.000 USD** |
| Tax rate của bài | **10%** — giả định riêng của bài, không phải mức thuế pháp lý áp dụng ngoài thực tế |
| Local/tax reporting currency trong case | `VND` |
| Tỷ giá dùng trong case | **1 USD = 25.000 VND**; tax owner đã giả định phê duyệt cùng tỷ giá cho sổ FI và tax basis |
| Legal requirement version | `LOCAL-REQ-V2`, do issue date 20/11/2026 |
| SAP feature / integration mapping | `SAP-FUNC-R4` / `EINV-MAP-2.0` |
| Số lượng hàng và nghiệp vụ nguồn | Đã được xác nhận đúng; bài tập tập trung vào FI, thuế, FX và truyền hóa đơn |

Để cô lập sai lệch, **không có chiết khấu, phí dịch vụ, withholding tax, tỷ giá thanh toán, FX gain/loss, nhiều thuế suất hay điều chỉnh khác**. Các giá trị đều tròn theo VND nên không có chênh lệch làm tròn ở ca chính.

### 5.2. Số tiền kỳ vọng

```text
Net document currency    = 1.000 USD
Tax document currency    = 1.000 × 10% = 100 USD
Gross document currency  = 1.100 USD

Net local/tax basis      = 1.000 × 25.000 = 25.000.000 VND
Tax local               = 25.000.000 × 10% = 2.500.000 VND
Gross local             = 25.000.000 + 2.500.000 = 27.500.000 VND
```

Theo **mô hình kế toán đơn giản** của case, nếu FI invoice đã post và tax code hợp lệ:

| Khoản FI | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Customer AR | **27.500.000** | — |
| Revenue | — | **25.000.000** |
| Output tax | — | **2.500.000** |
| **Tổng** | **27.500.000** | **27.500.000** |

Trong document currency của case, tổng công nợ là **1.100 USD**, gồm net 1.000 USD + tax 100 USD. Cách một tenant SAP thực tế lưu và hiển thị tax/base ở các currency và account line phụ thuộc loại giao dịch, exchange rate type, tax procedure, document splitting và định giá; bảng chỉ mô tả logic kiểm tra của ví dụ.

**Điểm phải làm rõ:** tỷ giá dùng để ghi sổ FI và tỷ giá để quy đổi **giá trị thuế trên hóa đơn địa phương** có thể khác nếu yêu cầu pháp lý hoặc quy định thuế chỉ định cách tính riêng. Ở bài này chúng được **giả định giống nhau để đối chiếu**, không coi đó là quy tắc phổ quát. Nếu có hai tỷ giá hợp lệ, ma trận phải chỉ rõ hai công thức và trường chứng từ tương ứng; chênh lệch đúng quy tắc không tự động là lỗi.

### 5.3. Snapshot payload để đối soát

Ví dụ payload trung gian có thể kiểm:

```json
{
  "sourceSystem": "S4-FIN-PRD",
  "companyCode": "1000",
  "sapBillingDocument": "9000000120",
  "fiscalYear": "2026",
  "invoiceReference": "INV-LOCALX-0120",
  "issueDate": "2026-11-20",
  "legalVersion": "LOCAL-REQ-V2",
  "mappingVersion": "EINV-MAP-2.0",
  "buyerId": "BUY-0098",
  "buyerIdType": "TAX_ID",
  "documentCurrency": "USD",
  "taxReportingCurrency": "VND",
  "exchangeRateVndPerUsd": "25000",
  "netDocument": "1000.00",
  "taxDocument": "100.00",
  "grossDocument": "1100.00",
  "netReporting": "25000000",
  "taxReporting": "2500000",
  "grossReporting": "27500000",
  "messageKey": "1000:2026:9000000120:ISSUE:1"
}
```

Các trường JSON **là schema minh họa do nhóm dự án đặt**, không phải mẫu API chính thức của một provider. Trường `messageKey` là khóa chống phát hành trùng theo **hành động nghiệp vụ/version tương ứng**; khi điều chỉnh hóa đơn đã phát hành phải thiết kế reference và khóa nghiệp vụ mới theo quy trình. Payload cần được quản lý truy cập vì dữ liệu khách hàng và hóa đơn có thể nhạy cảm.

## 6. Quy trình kiểm chứng theo ba phía

### Bước 1 — Kiểm bộ yêu cầu hiệu lực

Lấy `issueDate = 20/11/2026` và xác định trong **mô hình này** phải dùng `LOCAL-REQ-V2`. Xác nhận R-01 đến R-07 thuộc phạm vi giao dịch. Khi triển khai thật, tax owner phải cho biết quy tắc chọn version theo **sự kiện pháp lý nào** và cách áp dụng với invoice điều chỉnh/phát hành sau cutoff; không tự lấy `FI posting date` thay cho invoice issue date.

### Bước 2 — Kiểm dữ liệu và chứng từ SAP

Xác minh source document thực sự đã **post** hoặc đã đạt trạng thái phát hành theo thiết kế; đúng customer, company code, invoice type, tax code, USD/VND, `1.000 USD` net, `100 USD` tax, `27.500.000 VND` gross và các trường buyer master. Lưu FI accounting document + fiscal year, tax line, exchange-rate data và thời điểm hạch toán. Nếu SAP không có trường mới, ghi **functional gap** và owner; không mặc định provider có thể tự tạo thông tin pháp lý chưa tồn tại.

### Bước 3 — Kiểm bản chuyển đổi và mapping

Từ source SAP lấy một **snapshot bất biến** của dữ liệu phát hành và ghi version: SAP function/config `SAP-FUNC-R4`, legal `LOCAL-REQ-V2`, mapping `EINV-MAP-2.0`. Trong integration log, kiểm từng trường theo ma trận: `buyerIdType`, `taxReportingCurrency`, exchange rate, tax basis, tax amount, document reference và currency. Nếu provider có đổi định dạng (ví dụ nhóm dấu thập phân hoặc mã hóa tiền), đối chiếu **giá trị có cùng ý nghĩa sau chuyển đổi**, không chỉ so chuỗi ký tự.

### Bước 4 — Kiểm phản hồi phát hành và trạng thái pháp lý

Đối chiếu `messageKey`, internal request ID, provider transaction ID, external invoice ID và mọi authority response nếu luồng có bước đó. Kiểm **trạng thái cuối theo loại chứng từ**, chữ ký, bản thể hiện/tệp dữ liệu, thời điểm và lý do từ chối. Không lấy HTTP 200 hoặc một response “received” làm chứng cứ hóa đơn đã phát hành hợp lệ.

### Bước 5 — Đối chiếu kế toán với hóa đơn đã được phát hành

So cùng buyer, seller, issue date, invoice type, currency, net, tax, gross, invoice reference và tax reporting figures giữa **FI/SD**, **outbound payload** và **hóa đơn cuối**. Nếu FI tax amount khác provider invoice, dừng quy trình đóng đối soát để xác định nguồn sai; không tự sửa bên ngoài mà bỏ chứng từ FI và audit trail.

### Bước 6 — Bàn giao vận hành

Ghi test case/pass, owner, bằng chứng FI–payload–response, tiêu chí xử lý exception, lịch đối soát, retry policy, quyền xem dữ liệu, phiên bản đã deploy và rollback plan. Với hóa đơn đã phát hành hợp lệ, rollback mapping **không được xóa lịch sử**; mọi sửa nội dung phải dùng quy trình điều chỉnh/thay thế/hủy được áp dụng theo quy định hiệu lực.

## 7. Các ca lỗi độc lập và cách truy nguyên nhân

Các ca A–E **độc lập**: mỗi ca bắt đầu từ dữ kiện chuẩn mục 5 với **chỉ một sai lệch nêu riêng** (trừ khi ca đó mô tả điều kiện khác). Không cộng dồn lỗi của các ca để kết luận tổng giá trị.

### Ca A — Dùng sai phiên bản mapping sau mốc hiệu lực

Tại `issueDate = 20/11/2026`, SAP đã lưu đúng `buyerIdType = TAX_ID` và `taxReportingCurrency = VND`, nhưng integration vẫn chọn `EINV-MAP-1.0`, chỉ truyền các trường kiểu V1. Provider có thể trả về lỗi thiếu trường bắt buộc theo `LOCAL-REQ-V2`.

**Chẩn đoán:** so version registry `LOCAL-REQ-V2`, SAP snapshot, outbound payload thực tế và mapping version tại thời điểm gửi. Nếu SAP có dữ liệu đúng nhưng payload thiếu trường, **root cause ưu tiên ở mapping/routing/deployment của integration**, không phải tax code hay người nhập BP. Kiểm feature flag, effective date routing, cache/queue đã tạo trước mốc chuyển, API endpoint và environment.

**Khắc phục:** owner tích hợp deploy hoặc bật `EINV-MAP-2.0` đã được kiểm thử, lấy lại **cùng dữ liệu gốc hợp lệ**, kiểm request status trước khi retry để tránh tạo hóa đơn trùng. Ghi request ID và response sau xử lý; tax owner xác minh trường/phiên bản và tài liệu phát hành cuối.

### Ca B — SAP tính thuế sai do cấu hình nội bộ

Ở ca này, tax owner **giả định phê duyệt 10%** cho giao dịch mô phỏng, nhưng SAP tax code thực tế áp dụng **8%**. Những trường khác, kể cả tỷ giá `25.000 VND/USD`, đều đúng.

```text
Net tax basis            = 25.000.000 VND
Tax đúng theo case (10%) =  2.500.000 VND
Tax SAP tính sai (8%)    =  2.000.000 VND
Thiếu output tax         =    500.000 VND
Gross đúng              = 27.500.000 VND
Gross theo 8%           = 27.000.000 VND
```

**Root cause ở SAP/master data/configuration hoặc lựa chọn tax code**, vì payload lấy số sai từ chứng từ nguồn. Provider có thể kiểm sai lệch nhưng **không được tự nâng số thuế lên 2,5 triệu rồi phát hành trong khi FI vẫn ghi 2 triệu** mà không có quy trình sửa chứng từ. Kiểm tax code determination, tax procedure, tính chất customer/material/service, tax date và FI/SD pricing; xử lý chứng từ nguồn theo quyền và quy định trước khi phát hành lại.

### Ca C — Provider chuyển đổi tỷ giá khác số được phê duyệt

SAP/FI và payload chuẩn ghi **1 USD = 25.000 VND**, nhưng provider bỏ qua giá trị reporting đã tính, tự đổi thành **25.200 VND/USD**. Giả định pháp lý của case quy định phải dùng tỷ giá 25.000 đã được phê duyệt:

| Số liệu VND | SAP / payload chuẩn (25.000) | Provider sai (25.200) | Provider cao hơn |
|---|---:|---:|---:|
| Net | **25.000.000** | **25.200.000** | **200.000** |
| Tax 10% | **2.500.000** | **2.520.000** | **20.000** |
| Gross | **27.500.000** | **27.720.000** | **220.000** |

Kiểm **đơn vị chiều tỷ giá** (`VND/USD` chứ không phải `USD/VND`), exchange-rate type, ngày tỷ giá, currency decimal places, rounding và vị trí provider tính lại. Nếu luật thực yêu cầu một tỷ giá **khác** tỷ giá FI, phải **thiết kế hai bộ số liệu có căn cứ** thay vì kết luận chênh lệch nào cũng sai. Trong case này, provider sai mapping/computation vì đã vi phạm rule phê duyệt; **220.000 VND là chênh lệch gross hóa đơn**, chưa tự động là **chênh lệch tỷ giá đã thực hiện** trên payment.

### Ca D — Dịch vụ nhận request nhưng cơ quan tiếp nhận từ chối

SAP có chứng từ đúng, integration log `SENT_TO_PROVIDER`, provider đã trả ID và trạng thái nhận request. Sau đó provider trả về **phản hồi từ chối** từ hệ thống bên ngoài trong luồng mô phỏng, kèm mã lỗi cấu trúc. Đây là lỗi **trạng thái phát hành/chấp nhận**, không chứng minh FI invoice đã tự hủy.

**Xử lý:** lưu message ID, provider ID, external response, timestamp, payload version và chứng từ nguồn; kiểm nguyên nhân rejection rồi sửa đúng lớp được phép. Nếu request ban đầu đang `TIMEOUT/UNKNOWN`, trước hết **query status bằng khóa idempotent/business key**, không gửi lệnh issue mới vô điều kiện. Chỉ đóng case sau khi có bằng chứng trạng thái pháp lý cuối và tài liệu hóa đơn phù hợp. Bút toán FI chỉ được sửa/cancel theo nghiệp vụ và quy trình có thẩm quyền, không do việc một HTTP request bị lỗi.

### Ca E — Nhầm ngày chọn version quanh cutoff

Giả sử draft invoice được tạo **31/10/2026**, FI posting date **01/11/2026**, nhưng **issue date là 02/11/2026**. Theo **quy tắc bài tập đã định nghĩa** version theo issue date, phải chọn **`LOCAL-REQ-V2`**. Nếu hệ thống chọn V1 theo ngày draft hoặc ngày tạo hàng đợi, đây là lỗi xác định phiên bản.

Ở hệ thống thật, thời điểm pháp lý để áp dụng thay đổi có thể khác **issue date**; cần nguồn luật/transition rule và phân loại **invoice gốc, điều chỉnh, thay thế, lập trước nhưng gửi sau**. Vì thế một bộ test gần cutoff phải gồm ít nhất ngày trước, đúng và sau hiệu lực; thay đổi metadata version không được tự sửa/hủy hóa đơn đã phát hành.

## 8. Tách sai dữ liệu chủ, cấu hình SAP, mapping và provider

| Triệu chứng | Kiểm đầu tiên | Nguyên nhân khả dĩ | Chủ xử lý |
|---|---|---|---|
| Buyer ID sai cả ở SAP và hóa đơn | BP/customer master, source version, validation | Dữ liệu chủ hoặc thao tác nguồn | Master data owner + Sales/Tax |
| SAP buyer type đúng, outbound payload thiếu | Mapping version, field extraction, transformation | Integration deployment/mapping | Integration owner |
| SAP tax code tính 8% nhưng rule bài đòi 10% | FI/SD pricing/tax determination, tax code | Cấu hình/dữ liệu nghiệp vụ SAP | SAP FI/SD + Tax |
| SAP và payload cùng 25.000 nhưng provider xuất 25.200 | Provider conversion rules, schema, amount override | Provider hoặc mapping | Integration + provider + Tax |
| Provider trả HTTP success nhưng authority rejected | External status và response code | Validation/điều kiện ngoài SAP | Provider/Compliance |
| Hai số hóa đơn ngoài cho một SAP document | Message key, retry, status query, original reference | Gửi lặp/idempotency lỗi | Integration/provider + Tax |
| Phiên bản cũ áp cho issue date mới | Effective-date rule, queue time, cache, cutoff test | Chọn version sai | Tax + Integration |
| FI doanh thu/thuế khác invoice đã phát hành | Document link, tax currency, rounding, correction flow | Sai một hoặc nhiều lớp | FI + Tax + provider |

**Không được giao provider “sửa cho đúng” khi dữ liệu gốc trong SAP sai**, vì sẽ phá chuỗi đối chiếu thuế–doanh thu/công nợ. Ngược lại, không sửa FI khi FI đúng nhưng provider mapping sai. Cần xác nhận **nguồn dữ liệu chuẩn (*system of record*) cho từng trường** trước khi chọn hành động.

### 8.1. Các điểm khó riêng với ngoại tệ

| Điểm kiểm | Câu hỏi cần trả lời |
|---|---|
| Document currency | Khách hàng, hợp đồng và chứng từ gốc dùng tiền gì? Việc lập hóa đơn ngoại tệ có được phép trong tình huống pháp lý cụ thể? |
| Company-code currency | SAP local currency là gì? Lấy giá trị từ FI entry nào và ngày hạch toán nào? |
| Tax/reporting currency | Cơ quan thuế yêu cầu thể hiện hoặc báo cáo bằng tiền gì? Có conversion riêng với FI không? |
| Exchange rate | Quy tắc chọn nguồn, loại tỷ giá, ngày hiệu lực, chiều quy đổi, decimal places, manual override là gì? |
| Rounding | Làm tròn theo line, theo tax group hay header? Mức precision và thứ tự phép tính có được phê duyệt? |
| FI vs invoice date | Posting date có khác issue date/tax date không? Điều đó ảnh hưởng conversion, version và báo cáo thế nào? |
| Credit memo/adjustment | Dùng tỷ giá/ngày nào, tham chiếu original invoice ra sao theo rule hiện hành? |
| Payment FX difference | Khoản chênh lệch tỷ giá thanh toán được hạch toán riêng với số thuế trên hóa đơn như thế nào? |

Nếu có khác biệt làm tròn nhỏ, phải phân tích **quy tắc làm tròn được phê duyệt**, không bỏ qua hoặc bù vào một dòng ẩn. Trong ví dụ chính các số đều tròn; môi trường thật cần thêm test số lẻ, nhiều item, nhiều tax rate và số âm của credit memo.

## 9. Kế hoạch kiểm thử thay đổi phiên bản

| Test ID | Dữ kiện đầu vào | Kỳ vọng | Bằng chứng bắt buộc |
|---|---|---|---|
| `TC-VERSION-01` | Issue date 31/10/2026, case V1 hợp lệ | V1 theo quy tắc mô phỏng | Legal version + payload version + trace |
| `TC-VERSION-02` | Issue date 01/11/2026 và buyer type hợp lệ | V2, đủ hai trường mới | SAP source, payload, response |
| `TC-VERSION-03` | Draft 31/10 nhưng issue date 02/11 | V2, không lấy draft date | Cutoff rule + metadata |
| `TC-MAP-01` | SAP buyer type có, mapping 1.0 | Phát hiện thiếu field và chặn/đánh lỗi phù hợp | Payload diff, lỗi validation |
| `TC-TAX-01` | Tax rate được phê duyệt 10%, SAP lỡ áp 8% | Phát hiện lệch 500.000 VND tax | FI lines, tax code, exception |
| `TC-FX-01` | 1.000 USD × 25.000, 10% | Net 25m, tax 2,5m, gross 27,5m VND | FI, payload, invoice cuối |
| `TC-FX-02` | Provider đổi 25.200 | Phát hiện lệch gross 220.000 VND | Provider output, FX mapping |
| `TC-IDEMP-01` | Request timeout rồi retry | Không tạo hóa đơn trùng khi trạng thái chưa rõ | Business key, query response, audit |
| `TC-ERROR-01` | Provider accepted rồi external rejected | Trạng thái không bị coi là phát hành thành công | External status, error response |
| `TC-ADJ-01` | Invoice đã phát hành cần điều chỉnh | Bảo toàn original link và quy trình được duyệt | FI/SD adjustment, provider reference |

**Test độc lập:** từng test bắt đầu từ baseline phù hợp, không sửa chung một invoice đã phát hành để tái sử dụng cho mọi ca. Với dữ liệu cần rollback, dùng sandbox/tenant thử nghiệm; phiên bản production và schema ngoài thực tế chỉ chuyển khi có sign-off.

### Điều kiện go-live và rollback

1. Tax/Legal owner ký xác nhận **rule source, effective/transition dates, applicability và test scope**.
2. SAP owner xác nhận release/config, data master, tax code, currency, extension và tham chiếu chứng từ phù hợp.
3. Provider/integration xác nhận mapping/schema version, endpoint, ký/gửi, retry, idempotency, timeout, callback, khả năng query status và SLA.
4. Có test **happy path, negative path, cutoff, duplicate prevention, adjustment/replacement, wrong currency, field missing**, cùng bằng chứng đối soát FI–payload–invoice–response.
5. Có phương án xử lý queue chưa gửi/đang xử lý ở mốc chuyển version; không để đồng thời hai mapping không rõ hiệu lực xử lý cùng một invoice.
6. Có kế hoạch rollback cho **chức năng kỹ thuật chưa phát hành** và quy trình chỉnh sửa pháp lý riêng cho **hóa đơn đã phát hành**; không rollback bằng cách ghi đè signed invoice/response lịch sử.

## 10. Bài tập thực hành

Dùng bộ giả lập `LOCAL-X` ở mục 4 và invoice ở mục 5. Nêu rõ đây là **quy tắc đào tạo**, không trích dẫn nó như quy định pháp luật Việt Nam hiện hành. **Các ca A–E là độc lập**, không cộng dồn sai lệch.

### Bài 1 — Lập ma trận version

1. Ghi ba phiên bản khác nhau cho yêu cầu địa phương, chức năng SAP và mapping provider; giải thích vì sao một phiên bản đúng **không chứng minh** toàn quy trình đúng.
2. Với invoice issue date `20/11/2026`, xác định version yêu cầu và hai trường mới cần có trong payload.
3. Lập ma trận năm cột: `REQ-ID`, dữ liệu nguồn, SAP owner, phần việc provider, bằng chứng PASS/FAIL cho `R-01` đến `R-05`.

### Bài 2 — Đối chiếu FI và hóa đơn ngoại tệ

1. Tính net/tax/gross ở USD và VND theo **1 USD = 25.000 VND**, thuế giả lập **10%**; lập bút toán FI theo VND.
2. So với provider dùng `25.200 VND/USD`: tính chênh net, tax và gross. Giải thích tại sao không thể tự gọi gross gap là exchange gain/loss của thanh toán.
3. Nếu tax owner đưa ra tỷ giá tính thuế hợp lệ khác tỷ giá FI, ma trận cần bổ sung những trường nào để phân biệt hai cách tính?

### Bài 3 — Xác định nơi sửa lỗi

Cho từng ca:

- SAP có `buyerIdType`, payload thiếu; provider trả lỗi thiếu trường.
- SAP tax code tính 8% thay vì rule bài tập 10%.
- Provider nhận request nhưng external response rejected.
- Timeout khi gửi, nhân viên muốn bấm phát hành lại ngay.

Xác định hệ thống gốc gây lỗi, log/chứng từ cần lấy, owner, cách xử lý và điều kiện nghiệm thu. Không dùng một lệnh “gửi lại” chung cho mọi lỗi.

### Bài 4 — Cutoff và thay đổi yêu cầu

Một draft tạo 31/10/2026, FI post 01/11/2026, issue date 02/11/2026. Xác định version theo **rule mô phỏng**, nêu ba test nên chạy ở mốc hiệu lực, và liệt kê các câu hỏi pháp lý phải xác minh lại khi triển khai tại Việt Nam thực tế.

### Bài 5 — Bộ bằng chứng nghiệm thu

Thiết kế bản ghi đối soát có ít nhất: SAP source document/company code/year, FI tax lines, legalVersion, SAP function/config version, mappingVersion, original payload hash/reference, provider transaction ID, external invoice ID, external final status/time, net/tax/gross từng currency, approval và owner. Mô tả cách phát hiện một invoice đã post FI nhưng chưa được phát hành hợp lệ.

## 11. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án mẫu sau khi tự giải các ca</summary>

### Bài 1

- Invoice issue date `20/11/2026` dùng **`LOCAL-REQ-V2` theo rule đào tạo**; payload phải có **`buyerIdType`** và **`taxReportingCurrency`**.
- Chức năng SAP `SAP-FUNC-R4` có thể lưu các giá trị; chỉ mapping `EINV-MAP-2.0` trong dữ kiện bài truyền đủ các trường V2.
- Ma trận đạt khi mỗi requirement có source/owner, mapping, test input, actual payload, response và sign-off. “SAP mới nhất” hoặc “provider nói hỗ trợ” chưa đủ.

### Bài 2

| Currency | Net | Tax 10% | Gross |
|---|---:|---:|---:|
| USD | **1.000** | **100** | **1.100** |
| VND theo 25.000 | **25.000.000** | **2.500.000** | **27.500.000** |
| VND provider sai theo 25.200 | **25.200.000** | **2.520.000** | **27.720.000** |
| Chênh lệch VND | **+200.000** | **+20.000** | **+220.000** |

Bút toán case: **Nợ AR 27.500.000 VND / Có Revenue 25.000.000 VND / Có Output tax 2.500.000 VND**. Khoản gross gap là sai đối soát giá trị hóa đơn theo rule case, **không phải mặc nhiên chênh tỷ giá thực hiện khi thanh toán**. Nếu luật quy định tỷ giá thuế khác FI, cần lưu **hai tỷ giá, nguồn, exchange-rate type, ngày tỷ giá, tax basis, tax amount, currency và rule/rounding riêng**, có tax owner duyệt.

### Bài 3

- SAP đúng nhưng payload thiếu `buyerIdType`: kiểm `EINV-MAP-1.0` so `2.0`, outbound payload và feature flag; **integration owner** sửa mapping, không nhập buyer type giả.
- SAP tính 8%: thuế chỉ **2.000.000 VND** thay vì **2.500.000**, thiếu **500.000**; **SAP FI/SD + Tax** xử lý tax determination và chứng từ nguồn, provider không tự đẩy tax lên để che lệch FI.
- Provider received nhưng external rejected: tách trạng thái, lưu external error/response, xử lý đúng nguyên nhân; **không đánh dấu đã phát hành hợp lệ**.
- Timeout: query trạng thái bằng `messageKey`/provider reference trước, kiểm idempotency và kết quả; **không bấm issue thêm một chứng từ mới** khi chưa biết request đầu đã xử lý đến đâu.

### Bài 4

- Theo rule case lấy **issue date 02/11/2026**, nên chọn **V2** dù draft trước 01/11.
- Test 31/10 (V1), 01/11 (V2) và 02/11 với draft cũ nhưng issue mới (V2); thêm negative test dữ liệu thiếu và invoice điều chỉnh nếu scope cho phép.
- Tại Việt Nam thực tế phải đối chiếu **văn bản hiệu lực**, đối tượng áp dụng, loại hóa đơn, sự kiện chọn version, quy định chuyển tiếp, trường bắt buộc, số hóa đơn/ký/gửi, cách quy đổi tiền và xử lý điều chỉnh theo tài liệu chính thức.

### Bài 5

- Đối chiếu **SAP FI/SD → payload version → provider transaction → external invoice/document → final status** bằng cùng document key và currency. Nếu SAP đã post nhưng status ngoài **rejected/unknown**, hoặc không có external invoice ID/receipt theo quy trình yêu cầu, **chưa được đóng là phát hành thành công**.
- Mọi bản ghi chỉnh sửa phải giữ ID gốc, timestamp, lý do, phê duyệt, bản nội dung và kết quả; không xóa log thất bại hay ghi đè chứng từ đã phát hành.

</details>

## 12. Checklist đóng khoảng trống yêu cầu địa phương

- [ ] Có **nguồn yêu cầu chính thức, văn bản/bản hiệu lực, ngày chuyển tiếp, loại giao dịch** và người phê duyệt.
- [ ] Phân biệt rõ legal requirement version, SAP/localization release, config snapshot, API/mapping version và invoice data version.
- [ ] Từng requirement có ID, applicability, SAP source/master data, functional owner, provider responsibility và test evidence.
- [ ] Customer/vendor identifiers, địa chỉ, tax code, invoice type và currency được kiểm ở nguồn, không dựa vào việc provider tự sửa.
- [ ] Document currency, local currency, tax/reporting currency, tỷ giá, ngày tỷ giá, chiều quy đổi và rounding đã có quy tắc được duyệt.
- [ ] Số net/tax/gross trên FI/SD, payload và tài liệu hóa đơn cuối khớp, hoặc có giải thích chênh lệch hợp pháp bằng rule riêng.
- [ ] Trạng thái SAP posted, provider received, external accepted/rejected và business reconciled được lưu **riêng**, có bằng chứng tương ứng.
- [ ] Retry có idempotency/query status; không tạo invoice duplicate sau timeout hoặc callback trễ.
- [ ] Điều chỉnh/thay thế/hủy giữ liên kết original và tuân theo quy trình pháp lý; không rollback bản đã phát hành bằng overwrite.
- [ ] Bộ test bao phủ version cutoff, thiếu trường, sai thuế, sai tỷ giá, tax rounding, rejected, delayed response, duplicate và credit memo.
- [ ] Có sign-off của Tax/Legal, SAP FI/SD/MM, Integration, provider và chủ sở hữu vận hành theo phạm vi.
- [ ] Tài liệu triển khai chỉ khẳng định những gì được đối chiếu trên **đúng tenant, đúng release, đúng provider contract và đúng yêu cầu hiệu lực**.

**Nguyên tắc kết luận:** mỗi yêu cầu địa phương phải có **bằng chứng pháp lý có hiệu lực**, **cách tạo dữ liệu đúng trong SAP**, **cách nhà cung cấp hóa đơn chuyển và xử lý dữ liệu**, và **bằng chứng kết quả cuối nối lại FI/SD/MM**. Chỉ khi truy được cả chuỗi này, doanh nghiệp mới có cơ sở nói giải pháp đáp ứng phiên bản yêu cầu đã xác định; một file hóa đơn “gửi được” hoặc một bút toán FI “cân” riêng lẻ chưa đủ.
