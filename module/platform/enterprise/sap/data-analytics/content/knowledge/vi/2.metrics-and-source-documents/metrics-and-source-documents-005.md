# Xác định trạng thái chứng từ được đưa vào báo cáo

> Trạng thái chỉ có ý nghĩa khi gắn với đúng đối tượng và đúng câu hỏi báo cáo. Một hóa đơn đã tạo, một chứng từ đã ghi sổ và một khoản đã bù trừ không phải ba cách gọi của cùng một sự kiện; bộ lọc phải chứng minh vì sao từng dòng được tính, bị loại hoặc chuyển sang danh sách cần xử lý.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt trạng thái của Billing, chứng từ kế toán, quy trình phê duyệt, bù trừ và lượt nạp dữ liệu.
- Lập bảng quyết định đưa chứng từ vào một chỉ tiêu, kèm nguồn trạng thái, thời điểm hiệu lực và lý do loại.
- Kiểm chứng số liệu khi hóa đơn bị hủy, chứng từ gốc có bút toán đảo hoặc một khoản được thanh toán sau ngày chốt.
- Đối chiếu tập dòng hợp lệ, số tiền có dấu và phạm vi người dùng thay vì chỉ so tổng báo cáo.
- Thiết kế cách xử lý trạng thái chưa biết, nạp thiếu và nhận lại dữ liệu mà không âm thầm công bố một số tổng thiếu.

## 1. Bắt đầu từ hợp đồng chỉ tiêu

Câu yêu cầu “chỉ lấy chứng từ hợp lệ” chưa đủ để triển khai. Hợp lệ cho báo cáo hàng đợi xử lý có thể là chưa ghi sổ; hợp lệ cho doanh thu kế toán lại có thể cần bằng chứng ghi sổ và lựa chọn tài khoản, ledger, kỳ phù hợp. Một quy tắc duy nhất như `status = completed` không diễn đạt được hai sản phẩm đó.

Trước khi chọn trạng thái, ghi rõ ít nhất sáu điều:

| Thành phần | Câu hỏi cần chốt | Ví dụ của bài |
|---|---|---|
| Chỉ tiêu | Đang đo điều gì? | Doanh thu đã ghi nhận trên các dòng tài khoản được chọn, không phải toàn bộ giá trị hóa đơn đã tạo |
| Đối tượng và grain | Một dòng là gì? | Một dòng doanh thu kế toán có khóa nguồn đầy đủ |
| Phạm vi | Hệ thống, công ty, ledger, ngày và tiền tệ nào? | Hệ sản xuất S1, công ty A/B, ledger L1, kỳ tháng 11, VND |
| Trạng thái cần chứng minh | Sự kiện nghiệp vụ nào đã xảy ra? | Có bút toán đã ghi sổ thuộc phạm vi, kể cả dòng đảo có dấu tương ứng |
| Thời điểm | Trạng thái hiện hành hay trạng thái tại một mốc? | Dữ liệu tại cutoff công bố đã nêu; đối với công nợ phải chốt thêm ngày khóa sổ cần tái hiện |
| Ngoại lệ và người xác nhận | Chưa biết thì xử lý ra sao, ai chấp nhận? | Dừng công bố phạm vi ảnh hưởng, đưa vào danh sách đối soát; kế toán nghiệp vụ xác nhận |

Kết quả của bước này không phải một ảnh màn hình bộ lọc. Đó là một hợp đồng có thể giải thích được với người sử dụng và người vận hành dữ liệu.

Trong ví dụ, “doanh thu đã ghi sổ” chỉ là tên của một chỉ tiêu nội bộ được giả định phê duyệt. Không suy ra rằng mọi bút toán có nguồn hóa đơn đều là doanh thu, hoặc chính sách ghi nhận doanh thu của doanh nghiệp nào cũng giống nhau.

## 2. Tách các trục trạng thái trước khi lọc

### 2.1. Vòng đời Billing khác với việc ghi sổ FI

Một chứng từ Billing có thể đã được tạo nhưng chưa chuyển thành công sang kế toán. Nó cũng có thể bị hủy trước hoặc sau khi phát sinh bút toán. Nhãn “completed” trên một ứng dụng cần được đọc theo nghĩa của ứng dụng đó, không tự chuyển thành “đủ điều kiện cộng vào doanh thu FI”.

API Billing Document Header của SAP mô tả riêng `AccountingPostingStatus`, `AccountingTransferStatus` và `BillingDocumentIsCancelled`. Các trường này trả lời các câu hỏi khác nhau: yêu cầu/kết quả posting, kết quả chuyển sang kế toán và tình trạng hủy. Không coi chúng là các tên thay thế cho cùng một field. [SAP Help: Billing Document Header](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/cb3caf09bd6749c59f0765981032b74e.html).

Trong hợp đồng mapping, ghi đúng tên nguồn được cung cấp bởi API/CDS của edition và phiên bản đang dùng. Một ký tự `C` trong trường này không chứng minh rằng ký tự `C` ở một trường khác cũng có cùng ý nghĩa. Không lấy nhãn dịch trên giao diện làm khóa logic ổn định khi nguồn đã có code list chính thức.

### 2.2. Parked không đồng nghĩa posted

Chứng từ parked là dữ liệu đã được lưu để tiếp tục hoàn thiện, kiểm tra hoặc ghi sổ. SAP nêu rằng thao tác park thông thường không cập nhật các số phát sinh kế toán như khi posting. Vì vậy, việc có số chứng từ hoặc xem được số tiền trong màn hình parked chưa chứng minh một khoản đã được ghi sổ. [SAP Help: Park Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/3c6ed253913e4608e10000000a174cb4.html).

Điều đó không làm parked trở thành dữ liệu “vô ích”. Nó có thể là nguồn cho danh sách công việc chưa hoàn tất. Báo cáo hàng đợi phải gọi rõ là giá trị đang chờ, có tuổi tồn đọng và người xử lý, không đổi tên thành doanh thu đã ghi nhận.

Tương tự, trạng thái phê duyệt là một trục riêng. “Đã phê duyệt” có thể cho phép bước tiếp theo nhưng chưa thay thế bằng chứng posting; “đang chờ phê duyệt” có thể là điều kiện vào worklist, không phải mặc định được cộng vào số thực tế.

### 2.3. Đảo và bị đảo không phải một trạng thái loại chung

Khi phân tích dữ liệu kế toán, cần giữ được vai trò của dòng gốc, dòng đảo và quan hệ tham chiếu giữa chúng. API Operational Journal Entry Item có các chỉ báo riêng như `IsReversal`, `IsReversed`, cùng thông tin chứng từ tham chiếu. Tên field phải được xác minh theo đúng nguồn, không tự áp cùng một schema cho mọi extract. [SAP Help: Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html).

Với chỉ tiêu dòng phát sinh theo kỳ, dòng gốc đã ghi sổ vẫn là một sự kiện có ngày, dấu và khóa. Dòng đảo là một sự kiện khác. Gắn cờ “đã bị đảo” lên dòng gốc không có nghĩa được xóa nó khỏi mọi kỳ quá khứ.

Không dùng quy tắc “bỏ tất cả dòng liên quan đến hủy/đảo” cho mọi báo cáo. Quy tắc chọn bộ chứng từ Billing hiện còn hiệu lực và quy tắc tổng hợp phát sinh kế toán theo kỳ có thể khác nhau, dù kết quả số ròng trong một mẫu nhỏ tình cờ bằng nhau.

### 2.4. Bù trừ không phải ghi nhận doanh thu lần nữa

Một khoản phải thu được bù trừ là thông tin về xử lý khoản mục công nợ. Nó không tự làm doanh thu của lần bán hàng trước đó biến mất, cũng không biến khoản thu tiền thành một dòng doanh thu mới. Báo cáo doanh thu và báo cáo công nợ cần tập dòng, dấu và cách dùng trạng thái riêng.

Công nợ tại ngày khóa sổ không thể được suy đơn giản từ “còn mở hôm nay”. Với mô hình open-item thông thường đã được xác nhận, phải xét cả ngày hạch toán và bù trừ sau ngày cần tái hiện. SAP cũng phân biệt lựa chọn open/cleared/all items và điều kiện ngày khóa sổ trong báo cáo line-item. [SAP Help: Display Line Item Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/ba77e6d5618047c9a306a33441267874.html).

Đặt riêng các tình huống bù trừ một phần, khoản dư, reset clearing hoặc thay đổi sau chốt để xác minh trong hệ thống thực. Không lấy một cột `cleared = true/false` hiện hành để cam kết tái hiện được mọi biến động lịch sử.

### 2.5. Lượt nạp thành công không phải chứng từ hợp lệ

Trạng thái dữ liệu ở Datasphere, BW/4HANA hoặc lớp staging trả lời việc thu nhận/xử lý dữ liệu; nó không tự trả lời việc nghiệp vụ đã posting hay đã hủy đúng hay chưa. Hai trục có thể kết hợp như sau:

| Trạng thái nghiệp vụ | Trạng thái dữ liệu | Kết luận cho chỉ tiêu đã ghi sổ |
|---|---|---|
| Đã ghi sổ, đúng phạm vi | Đã nhận đủ và kiểm chứng | Có thể đưa vào tập tính theo hợp đồng |
| Đã ghi sổ | Chưa nhận được hoặc thiếu quan hệ đảo | Chưa đủ bằng chứng để công bố đầy đủ |
| Chưa ghi sổ | Đã nạp thành công | Không thành posted chỉ vì nạp xong; có thể vào worklist riêng |
| Trạng thái mới chưa mapping | Đã nạp thành công | Ngoại lệ cần giải thích, không tự đổi thành “không tính = 0” |
| Đã ghi sổ | Nhận lại cùng khóa | Kiểm tra cập nhật/nhận lại, không mặc định là một phát sinh mới |

## 3. Viết quy tắc chọn thành bảng quyết định

Một bảng quyết định có thể dùng chung khung cho các đầu ra nhưng không dùng chung kết luận. Các nhãn `POSTED`, `PARKED`, `WAITING_ACCOUNTING` dưới đây là **nhãn ngữ nghĩa nội bộ của ví dụ**, không phải mã trạng thái mặc định của SAP.

| Điều kiện đã xác minh | Doanh thu đã ghi sổ | Hàng đợi Billing chờ kế toán | Danh sách FI parked | Lý do/bằng chứng cần giữ |
|---|---|---|---|---|
| Dòng doanh thu đã ghi sổ, đúng ledger/kỳ/công ty | Tính số có dấu | Không tính như tồn đọng | Không tính | Khóa bút toán, tài khoản, ngày, số tiền, loại tiền |
| Dòng đảo đã ghi sổ, thuộc kỳ được hỏi | Tính theo dấu chuẩn hóa của dòng | Không tính như tồn đọng | Không tính | Khóa đảo và liên kết nguồn để giải thích |
| Billing cần posting nhưng chưa có bút toán, chưa hủy | Không tính | Tính vào giá trị chờ theo grain của worklist | Không tính | Khóa Billing và nguyên nhân/chủ sở hữu xử lý |
| Chứng từ FI parked chưa posting | Không tính | Không tự nhập vào Billing worklist | Tính vào danh sách parked | Nguồn parked và trạng thái tại cutoff |
| Billing bị hủy trước khi posting, không có FI | Không tạo phát sinh doanh thu FI | Không còn là chờ posting bình thường | Không tự tạo parked | Giữ lý do loại và quan hệ hủy |
| Billing bị hủy sau khi đã posting | Quyết định trên tập bút toán gốc/đảo thực có | Có thể theo dõi thiếu bước đảo như ngoại lệ riêng | Không tự tạo parked | Không coi cờ canceled là bằng chứng toàn bộ bút toán bù đã đến đích |
| Chỉ có yêu cầu đảo dự kiến, chưa thực hiện | Không tự sinh một số tiền âm | Theo dõi yêu cầu nếu thuộc mục tiêu worklist | Tùy đối tượng thật, không tự suy | Tách yêu cầu, phê duyệt và bút toán thực |
| Trạng thái chưa biết hoặc bằng chứng mâu thuẫn | Không âm thầm xác nhận đầy đủ | Đưa vào ngoại lệ có chủ xử lý | Đưa vào ngoại lệ nếu đúng nguồn | Lưu raw value, nguồn, phạm vi ảnh hưởng và thời điểm phát hiện |

Đối với hủy Billing, SAP phân biệt trường hợp đã posting với trường hợp hủy trước posting. Trường hợp chưa posting có thể kết thúc mà không tạo journal entry; không được giả lập hai bút toán FI chỉ vì thấy hai chứng từ Billing trong chuỗi. Trường hợp đã posting cần chứng từ kế toán bù tương ứng; cách tự động hóa và thao tác cụ thể phải theo ứng dụng/phiên bản đang dùng. [SAP Help: Canceling Billing Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html).

### Hồ sơ mapping tối thiểu

Mỗi quy tắc cần biết nguồn nào quyết định nó, không chỉ có nhãn chuẩn hóa:

```yaml
report_rule:
  id: REV_POSTED_V1
  measure: posted_revenue
  business_scope: "S1; A/B; L1; posting period 11/2026; VND"
  grain: accounting_revenue_line
  lifecycle_source: "API/CDS cụ thể và phiên bản đã xác minh"
  raw_status_field: "field đã được mapping của đúng đối tượng"
  normalized_state: POSTED
  include_rule: "Dòng doanh thu đã ghi sổ trong phạm vi"
  reversal_rule: "Giữ dòng gốc/đảo theo ngày và số tiền có dấu; không xóa theo cờ hiện hành"
  unknown_rule: "Đưa vào ngoại lệ; chưa chấp nhận công bố đầy đủ phạm vi ảnh hưởng"
  owner: "Kế toán phụ trách định nghĩa chỉ tiêu"
  evidence: "Khóa dòng, query nguồn cùng phạm vi, mẫu kiểm thử và thời điểm công bố"
```

Đây là hồ sơ học tập, không phải cấu hình có thể đưa thẳng vào SAP. Khi triển khai cần thay toàn bộ mô tả bằng mapping đã được xác minh. Không chạy mã giả trên một tenant thật rồi gọi đó là kiểm thử đã đạt.

## 4. Luồng kiểm chứng trước khi công bố

```mermaid
flowchart TD
    A["Chốt chỉ tiêu, đối tượng và ngày chốt"] --> B["Đọc đúng field trạng thái và code list nguồn"]
    B --> C{"Trạng thái đã mapping và nhất quán?"}
    C -->|Không| D["Lưu ngoại lệ, phạm vi và người xử lý"]
    C -->|Có| E["Chọn tập dòng bằng quy tắc của từng đầu ra"]
    E --> F["Kiểm tra khóa, dấu và cặp gốc/đảo"]
    F --> G{"Dữ liệu đã đủ tại cutoff?"}
    G -->|Không| D
    G -->|Có| H["Đối chiếu tổng, công ty và tập khóa"]
    H --> I["Thử quyền đọc tổng và chi tiết"]
    I --> J["Lưu bằng chứng, phiên bản và quyết định công bố"]
```

Có ba loại bằng chứng bổ sung cho nhau:

1. **Bằng chứng nghiệp vụ:** người sở hữu xác nhận chứng từ nào có nghĩa gì và được đưa vào chỉ tiêu nào.
2. **Bằng chứng dữ liệu:** tập khóa và số tiền tại nguồn/đích cùng phạm vi đã khớp; không chỉ có thông báo job xanh.
3. **Bằng chứng tiêu thụ:** người dùng được cấp đúng phạm vi, xem đúng phiên bản/bộ lọc và không thấy số ngoài quyền.

Nếu một view chỉ trả dữ liệu posted thì việc không tìm thấy parked trong view đó không chứng minh rằng nguồn không có parked. Muốn nghiệm thu worklist parked phải có nguồn phù hợp và bằng chứng riêng. Tương tự, thiếu một trường hủy ở extract không có nghĩa mọi dòng đều chưa bị hủy.

## 5. Sản phẩm mẫu: một báo cáo thực tế và hai danh sách chờ

### 5.1. Phạm vi và dữ kiện

Doanh nghiệp giả định yêu cầu ba đầu ra tại cutoff 08:00 ngày 01/12/2026, giờ Việt Nam (UTC+07:00):

- **R-REV:** doanh thu đã ghi sổ của tháng 11, công ty A/B, ledger L1, VND.
- **Q-BILL:** Billing cần chuyển sang kế toán nhưng chưa hoàn tất, còn cần xử lý tại cutoff.
- **Q-PARK:** chứng từ FI parked chưa ghi sổ tại cutoff.

Tất cả số trong case tính bằng **triệu VND**. Kỳ vọng được cho trước để người học đối chiếu, không phải kết quả đo từ một tenant thực. Các mã `B-A1`, `J-A1` chỉ là nhãn; khóa triển khai phải chứa đủ định danh nguồn, công ty/năm/ledger/dòng phù hợp.

Bảng Billing và parked:

| Nhãn | Công ty | Giá trị thuần hoặc giá trị worklist | Trạng thái được xác minh tại cutoff | Bằng chứng/liên kết |
|---|---|---:|---|---|
| B-A1 | A | 100 | Đã posting; sau đó bị hủy | Đã có J-A1 và dòng đảo J-A2 cùng tháng |
| C-A1 | A | 100 | Chứng từ hủy của B-A1; đã posting | Quan hệ hủy B-A1; J-A2 phản ánh −100 theo dấu doanh thu |
| B-A2 | A | 90 | Hóa đơn thay thế đã posting | J-A3 |
| B-B1 | B | 80 | Đã posting | J-B1 |
| B-A3 | A | 40 | Chờ posting, còn hiệu lực, có lỗi cần xử lý | Chưa có bút toán; người xử lý được phân công |
| P-B1 | B | 15 | FI parked, chưa posting | Không phải hóa đơn Billing trong Q-BILL |
| B-A4 / C-A4 | A | 25 / 25 | Hủy trước posting, không có journal entry | Không còn nhu cầu posting, có chuỗi hủy để truy vết |

Bảng dòng doanh thu kế toán đã được đối chiếu:

| Khóa dòng rút gọn | Công ty | Vai trò | Ngày hạch toán | Số tiền theo dấu doanh thu | Tham chiếu |
|---|---|---|---|---:|---|
| J-A1/1 | A | Dòng gốc đã ghi sổ | 20/11/2026 | +100 | B-A1 |
| J-A2/1 | A | Dòng đảo đã ghi sổ | 22/11/2026 | −100 | J-A1/1 và C-A1 |
| J-A3/1 | A | Dòng thay thế đã ghi sổ | 22/11/2026 | +90 | B-A2 |
| J-B1/1 | B | Dòng gốc đã ghi sổ | 25/11/2026 | +80 | B-B1 |

“Số tiền theo dấu doanh thu” là measure đã chuẩn hóa trong case: doanh thu tăng mang dấu dương, phần giảm mang dấu âm. Nó không khẳng định số tiền raw của mọi API tài chính cũng mang dấu như vậy. Case chỉ cho các dòng doanh thu; không dùng tổng của toàn bộ bút toán Nợ/Có để đo doanh thu, không tự thêm thuế hay phải thu từ dữ kiện chưa được cấp.

### 5.2. Tính riêng từng đầu ra

R-REV có bốn khóa duy nhất:

```text
Công ty A = +100 −100 +90 = 90
Công ty B = +80 = 80
Toàn phạm vi A/B = 90 +80 = 170 triệu VND
```

Q-BILL có một đối tượng cần xử lý: `B-A3`, giá trị 40. Q-PARK có một đối tượng `P-B1`, giá trị 15. Cặp hủy trước posting `B-A4/C-A4` được giải thích trong danh sách loại, không cộng vào ba đầu ra này.

Không cộng `170 +40 +15 =225` rồi đặt tên “doanh thu”. Ba con số đo ba tập khác nhau, với grain và trạng thái khác nhau. Nếu có màn hình quản trị tổng hợp, trình bày chúng thành các thẻ có tên, phạm vi và cảnh báo rõ; việc thiết kế một chỉ tiêu dự kiến mới cần một hợp đồng khác.

### 5.3. Hồ sơ bàn giao hoàn chỉnh

| Đầu ra | Grain/tập được chọn | Kết quả chấp nhận của mẫu | Người xác nhận | Bằng chứng lưu |
|---|---|---|---|---|
| R-REV | Bốn dòng doanh thu đã ghi sổ | A=90; B=80; tổng=170; bốn khóa duy nhất | Chủ chỉ tiêu kế toán | Tập khóa nguồn/đích, số có dấu, phạm vi ledger/kỳ và bảng đối chiếu |
| Q-BILL | Một Billing chưa posting còn cần xử lý | B-A3; A=40; không có B-A4 đã hủy | Người quản lý quy trình Billing | Mapping trạng thái, nguyên nhân chờ, tuổi chờ, chủ xử lý |
| Q-PARK | Một đối tượng parked | P-B1; B=15; không vào R-REV | Kế toán xử lý parked | Nguồn parked, cutoff, trạng thái và liên kết sau posting nếu có |

Ba quyết định thiết kế quan trọng:

1. **Tách grain và metric:** không join trực tiếp từng dòng doanh thu với mọi trạng thái worklist rồi cộng một cột amount chung. Tách tập fact và điều kiện; tổng hợp khi đúng cấp chi tiết.
2. **Giữ dấu vết đảo:** R-REV giữ J-A1 và J-A2 với số có dấu. Có thể giải thích cả phát sinh và giá trị ròng, không dựa vào thao tác xóa một hóa đơn đã canceled.
3. **Lưu lý do loại/cách chuyển nhóm:** B-A3 khi posted sẽ không còn thuộc Q-BILL ở mốc mới; chỉ thêm vào R-REV theo dòng kế toán thực, ngày posting và phạm vi của mốc mới. Không thêm 40 vào cả worklist lẫn actual rồi gọi đó là một kết quả duy nhất.

### 5.4. Ngoại lệ 1: job nạp thiếu dòng đảo

Nguồn đã có đủ bốn dòng nhưng đích chỉ nhận J-A1/1, J-A3/1 và J-B1/1. Đích hiện có:

```text
A = 100 +90 = 190
B = 80
Tổng = 270, chênh nguồn = +100
```

Dù job báo thành công, R-REV chưa được nghiệm thu. Cần tìm phạm vi thiếu, kiểm tra bộ lọc loại dòng đảo, nguồn trích xuất, cutoff và log nhận; không sửa story bằng cách trừ tay 100. Khi nhận lại phạm vi đã sửa, kết quả phải có đúng bốn khóa và 170; không thành bảy dòng vì cộng thêm ba dòng cũ một lần nữa.

Một tổng đúng cũng có thể che lỗi: đích cho A=100, B=70 vẫn bằng 170 nhưng sai hai công ty. Vì vậy, phép thử phải kiểm tra cả 90/80 và các khóa, không chỉ ô tổng.

### 5.5. Ngoại lệ 2: gốc và đảo khác kỳ

Đây là **nhánh độc lập**, không cộng thêm vào bộ số ở trên: giả sử J-A1/1 là +100 ngày 30/11; J-A2/1 là −100 và J-A3/1 là +90 ngày 02/12. J-B1/1 vẫn +80 trong tháng 11.

Theo hợp đồng phát sinh theo ngày hạch toán, tháng 11 của phạm vi A/B bằng 180; riêng các dòng đã cho trong tháng 12 bằng −10; gộp hai tháng bằng 170. Trạng thái hiện hành “B-A1 đã bị hủy” không cho phép âm thầm sửa tháng 11 thành 80 hoặc 170.

Nếu người dùng muốn xem “hóa đơn hiện còn hiệu lực”, đó là góc nhìn khác; phải ghi rõ ngày, định nghĩa và cơ chế công bố. Không dùng nó để ghi đè báo cáo phát sinh đã chốt.

### 5.6. Ngoại lệ 3: khoản được bù trừ sau ngày cần báo cáo

Ví dụ **công nợ độc lập**: ngày 30/11 có hai khoản phải thu A=60 và B=40 đã ghi sổ. A được thanh toán và bù trừ toàn bộ ngày 02/12; B còn mở ngày 03/12. Không có bù trừ một phần hay reset clearing trong ví dụ.

Công nợ còn mở tại 30/11 là 100; công nợ còn mở tại 03/12 là 40. Lọc các dòng còn mở ở hiện tại rồi gắn nhãn “tại 30/11” sẽ bỏ nhầm 60. Việc A được bù trừ không tự giảm một chỉ tiêu doanh thu tháng 11.

### 5.7. Kiểm thử quyền và bản công bố

Với R-REV mẫu ban đầu, người dùng U-A chỉ được xem công ty A phải thấy 90 và ba dòng A. U-B thấy 80 và một dòng B. U-AB thấy 170 và bốn dòng. U-0 không có phạm vi đọc không được xem dòng **hoặc tổng** của A/B.

Giá trị không có quyền xem không phải “0 doanh thu”. Giao diện có thể từ chối hoặc không trả dữ liệu theo thiết kế được duyệt; không để một ô tổng không lọc làm lộ 170 cho U-0. Danh sách ngoại lệ cũng phải được áp quyền, vì khóa hoặc số tiền trong đó có thể tiết lộ giao dịch.

## 6. Đặt quy tắc ở đúng lớp dữ liệu và báo cáo

Trong một kiến trúc dùng CDS, Datasphere/BW và SAC, cần chỉ rõ lớp nào thực hiện từng phần. Ví dụ phân trách nhiệm sau không giả định mọi nguồn có cùng khả năng trích xuất hay delta:

| Lớp | Trách nhiệm cần chốt | Bằng chứng khi bàn giao |
|---|---|---|
| Nguồn SAP | Nghĩa field/code list; khóa đối tượng; mẫu chứng từ gốc, đảo và parked | Tài liệu đúng edition/release và query hoặc màn hình đối chiếu được phép |
| Thu nhận | Phạm vi bao phủ, cập nhật thay đổi trạng thái, nhận lại và phần chưa có kết quả rõ | Cutoff, danh sách khóa, log lỗi/ngoại lệ; không coi HTTP/job thành công là đủ |
| Mô hình dữ liệu | Mapping ngữ nghĩa, tập hợp được tính/loại, measure có dấu và tập worklist riêng | Bảng quyết định phiên bản hóa, kết quả 90/80/170 và 40/15 |
| SAC/đầu ra | Nhãn chỉ tiêu, bộ lọc ngữ cảnh, ngày chốt, quyền tổng/chi tiết | Ca thử người dùng thật đại diện và bản công bố |
| Vận hành | Xử lý trạng thái mới, thất bại giữa chừng và điều chỉnh sau công bố | Chủ xử lý, điều kiện tạm ngừng, biên bản kiểm chứng lại |

Đối với đường đọc live, bằng chứng cần nêu thời điểm truy vấn và dữ liệu nguồn đã được cập nhật đến đâu. Đối với bản sao/import, còn cần thời điểm nguồn và đích tương ứng. Không dùng chữ “live” hay “delta” như bảo đảm rằng mọi trạng thái nghiệp vụ sẽ luôn đầy đủ tức thì.

Một thay đổi từ parked sang posted cần xử lý đúng danh tính đối tượng tại mốc mới. Không suy rằng toàn bộ lịch sử parked sẽ tự biến mất khỏi kho hoặc vẫn là một số tiền bổ sung vào actual. Khi cần kiểm tra tuổi chờ trước posting, giữ lịch sử/snapshot phù hợp; khi cần hiện trạng, chọn phiên bản hiện hành theo hợp đồng đã xác minh.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Hệ quả hoặc nguyên nhân | Cách sửa và kiểm chứng |
|---|---|---|
| Chọn mọi hóa đơn đã tạo cho doanh thu FI | Chưa posting và parked bị trộn với actual | Định nghĩa nguồn fact và bằng chứng posting; mẫu phải cho actual 170, không phải 225 |
| Dùng một field “status” cho mọi đối tượng | Mã giống nhau nhưng khác nghĩa giữa Billing, FI và ETL | Lập mapping theo đối tượng, field, code list, edition/release; thử từng nhánh |
| Thấy canceled thì bỏ dòng gốc nhưng giữ dòng đảo | R-REV mẫu còn −100 + 90 + 80 = 70 | Đối chiếu tập gốc/đảo theo thời kỳ, giữ đúng dấu; không lọc một phía |
| Lọc bỏ reversal để “chỉ lấy bán hàng thật” | Mất dòng âm, mẫu tăng thành 270 | Kiểm tra khóa J-A2/1 và điều kiện trích xuất; sau sửa phải về 170 |
| Giữ số tiền parked trong actual sau khi posted | Lặp một nghĩa kinh tế ở hai trạng thái khác thời điểm | Tách worklist và posted fact, đối chiếu chuyển nhóm, khóa và cutoff |
| Dùng open hiện hành cho công nợ quá khứ | Bỏ các khoản đã bù trừ sau ngày khóa sổ | Chốt semantics key date, dùng nguồn thích hợp; ví dụ 30/11 = 100, 03/12 = 40 |
| Trạng thái lạ được coi là “loại khỏi báo cáo” mà không báo | Số tổng thiếu nhưng vẫn trông hoàn chỉnh | Ghi ngoại lệ và phạm vi ảnh hưởng; xác nhận mapping trước khi công bố đầy đủ |
| Tổng đúng nên bỏ qua quyền và đối chiếu chiều | Sai phân bổ hoặc lộ tổng ngoài quyền | Thử A = 90, B = 80, tập khóa và U-0; 100/70 không đạt dù tổng 170 |

## 8. Bài thực hành

### Bài 1. Chốt ba đầu ra

Đầu vào độc lập: các dòng doanh thu đã ghi sổ A=+100, A=−100, A=+90, B=+80, cùng kỳ và cùng đơn vị triệu VND. Có một Billing A=40 chờ posting, một FI parked B=15 và một cặp Billing A=25 hủy trước posting không có bút toán. Các trạng thái đều đã được xác minh tại cùng cutoff.

Lập bảng ba dòng cho doanh thu đã ghi sổ, Billing chờ posting và FI parked. Mỗi dòng ghi tập được chọn, kết quả, một trường hợp bị loại và người có thể xác nhận. Giải thích vì sao tổng 225 không được đặt tên doanh thu.

### Bài 2. Tổng đúng có chứng minh được đầy đủ không?

Nguồn chuẩn có bốn dòng J1=A+100, J2=A−100, J3=A+90, J4=B+80. Một lượt đích có J1/J3/J4, chưa có J2. Sau đó có một bảng sửa tay báo A=100, B=70 và tổng 170 nhưng không cung cấp tập khóa.

Tính sai lệch của lượt đích đầu; đánh giá bảng sửa tay; viết ba điều kiện có thể kiểm chứng trước khi chấp nhận nạp lại. Không dùng thay đổi trực tiếp số tổng làm biện pháp sửa.

### Bài 3. Trạng thái ở hai ngày

Một nhánh phát sinh có A+100 và B+80 ngày 30/11, A−100 và A+90 ngày 02/12, không còn dòng nào khác. Một nhánh công nợ riêng có A = 60 và B = 40 đã ghi sổ trước 30/11; A bù trừ toàn bộ 02/12, B còn mở 03/12, không có reset/partial clearing.

Lập hai bảng: phát sinh tháng 11/tháng 12/cộng hai tháng; công nợ còn mở tại 30/11 và 03/12. Chỉ ra hai cột thời gian/ngữ nghĩa không thể thay bằng một nhãn trạng thái hiện hành. Không cộng hai nhánh thành một chỉ tiêu.

### Bài 4. Trạng thái mới và quyền truy cập

Hệ thống đích nhận thêm một Billing A=20 với raw status `Z9`; nhóm chưa xác minh được nghĩa của nó. Báo cáo actual đã đối chiếu A = 90, B = 80. U-A chỉ có quyền A; U-0 không có quyền A/B. Trưởng nhóm yêu cầu “bỏ Z9 đi cho số tổng vẫn 170 rồi xuất ngay”.

Viết một biên bản quyết định ngắn gồm trạng thái công bố, phạm vi cần kiểm tra, người xác nhận mapping, hai bằng chứng cần thu thập và hai ca thử quyền. Phân biệt số 170 đã đối chiếu của tập cũ với lời cam kết báo cáo mới đã đầy đủ.

## 9. Câu hỏi tự kiểm tra

1. Vì sao có số chứng từ và thấy amount trên màn hình parked chưa chứng minh được một dòng đã thuộc actual FI?
2. Có thể dùng `BillingDocumentIsCancelled` để bỏ mọi dòng liên quan khỏi mọi báo cáo theo kỳ không? Vì sao?
3. Một job nạp xanh và ba khóa đúng có đủ nếu nguồn chuẩn phải có bốn khóa không?
4. Vì sao clearing sau ngày khóa sổ không có cùng ý nghĩa với reversal của một dòng doanh thu?
5. Trạng thái chưa mapping, dữ liệu không được cấp quyền và số tiền bằng 0 khác nhau ở điểm nào khi hiển thị kết quả?

## 10. Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Một bảng phù hợp:

| Đầu ra | Tập chọn và kết quả | Loại khỏi tập | Người xác nhận nghiệp vụ |
|---|---|---|---|
| Doanh thu đã ghi sổ | Bốn dòng; A = 90, B = 80, tổng 170 | Billing 40, parked 15, cặp hủy trước posting 25 | Chủ định nghĩa chỉ tiêu kế toán |
| Billing chờ posting | Một Billing A = 40 | Các Billing đã posting hoặc không còn cần posting sau hủy | Người quản lý quy trình Billing |
| FI parked | Một đối tượng B = 15 | Posted và Billing chỉ đang chờ nhưng không phải FI parked | Kế toán xử lý parked |

225 trộn các đối tượng và điều kiện khác nhau; 40 và 15 chưa được chứng minh là doanh thu đã ghi sổ. Có thể cùng hiển thị nhưng phải có tên và phạm vi riêng.

**Bài 2.** Lượt đích đầu cho A = 190, B = 80, tổng 270, thừa 100 so nguồn do thiếu dòng âm J2. Bảng sửa tay 100/70 sai hai công ty, không đủ bằng chứng tập khóa. Ba điều kiện tối thiểu: có đúng bốn khóa J1–J4 với số có dấu; phân bổ A = 90, B = 80 và tổng 170 khớp nguồn cùng cutoff; nhận lại cùng phạm vi không thêm khóa hoặc cộng lặp số. Có thể bổ sung thử quyền và log nguyên nhân bộ lọc đã sửa.

**Bài 3.** Hai bảng độc lập:

| Phạm vi phát sinh | Công ty A | Công ty B | Tổng triệu VND |
|---|---:|---:|---:|
| Tháng 11 | +100 | +80 | 180 |
| Tháng 12 | −100 + 90 = −10 | 0 | −10 |
| Hai tháng | 90 | 80 | 170 |

| Ngày công nợ cần tái hiện | Khoản A còn mở | Khoản B còn mở | Tổng triệu VND |
|---|---:|---:|---:|
| 30/11 | 60 | 40 | 100 |
| 03/12 | 0 | 40 | 40 |

Không xóa +100 khỏi tháng 11 bằng trạng thái hủy xuất hiện ở tháng 12. Cần ngày hạch toán/phạm vi kỳ cho phát sinh, và ngày bù trừ so với ngày cần tái hiện cho công nợ. Ngày đọc/nhận dữ liệu còn cần được lưu để giải thích cutoff; không thay thế các ngày nghiệp vụ bằng nó.

**Bài 4.** Biên bản quyết định mẫu:

| Mục | Nội dung quyết định và bằng chứng cần có |
|---|---|
| Trạng thái công bố | Chưa xác nhận bản báo cáo mới đầy đủ cho phạm vi có Z9; không bỏ dòng A = 20 im lặng để giữ tổng 170. |
| Phạm vi phải kiểm tra | Khóa Billing A = 20, raw value Z9, field nguồn, edition/release, cutoff và quan hệ với bút toán; giữ nguyên dữ kiện chưa xác minh trong ngoại lệ. |
| Người xác nhận mapping | Chủ quy trình Billing giải thích vòng đời; chủ chỉ tiêu kế toán phê duyệt tác động vào tập actual. Người vận hành dữ liệu cung cấp bằng chứng nhận đủ nhưng không tự quyết nghĩa nghiệp vụ. |
| Bằng chứng 1 | Code list hoặc quy tắc mở rộng đã được quản trị cùng dữ liệu nguồn chứng minh nghĩa Z9; không suy từ nhãn hiển thị hay một mã cùng tên ở đối tượng khác. |
| Bằng chứng 2 | Tập khóa và trạng thái bút toán thực tại cutoff, hoặc lý do chưa posting; đối chiếu lại phạm vi A sau khi quy tắc đã được xác nhận. |
| Ca thử U-A | Trên bản cũ đã kiểm chứng, thấy 90 và ba dòng A, không thấy dòng hoặc tổng 80 của B; danh sách ngoại lệ cũng chỉ lộ phạm vi A được phép. |
| Ca thử U-0 | Không thấy tổng 170, chi tiết A/B hoặc số 20 trong ngoại lệ; không chuyển dữ liệu bị từ chối thành kết quả doanh thu 0. |
| Bản cũ | Có thể giữ 170 dưới đúng nhãn phiên bản/phạm vi đã kiểm chứng, nếu chính sách công bố cho phép; không dùng nó làm bằng chứng bản mới đã đầy đủ. |

Lý do giữ trạng thái chưa chấp nhận là chưa biết Z9 làm thay đổi tập nào, không phải đã biết chắc rằng 20 phải được cộng vào doanh thu. Chỉ công bố lại phạm vi ảnh hưởng sau khi mapping, tập khóa, số theo công ty và ca thử quyền đều có bằng chứng khớp.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Park là lưu để tiếp tục xử lý, còn posting là bước tạo/cập nhật số liệu kế toán theo cơ chế nguồn. Số chứng từ và màn hình amount chưa đủ chứng minh bước posting đã xảy ra.
2. Không. Báo cáo phát sinh cần sự kiện gốc và đảo theo ngày có hiệu lực; một cờ hủy hiện hành có thể dẫn đến bỏ một phía hoặc sửa sai lịch sử. Báo cáo trạng thái Billing hiện hành cần hợp đồng khác.
3. Không. Thành công kỹ thuật không chứng minh đủ tập nghiệp vụ. Nếu thiếu một trong bốn khóa cần có thì phải giải thích và khắc phục trước khi chấp nhận đầy đủ.
4. Clearing xử lý khoản mục công nợ và ảnh hưởng câu hỏi còn mở tại mốc nào; reversal là một sự kiện kế toán đảo có quan hệ với dòng gốc. Không dùng cả hai làm cùng một phép trừ doanh thu.
5. Chưa mapping là chưa biết đủ nghĩa; không có quyền là bị giới hạn truy cập; 0 là kết quả tính có bằng chứng trong phạm vi đã xác định. Gộp cả ba thành 0 vừa che lỗi dữ liệu vừa có thể làm sai cách hiểu của người dùng.

</details>

## 11. Checklist nghiệm thu quy tắc trạng thái

- [ ] Chỉ tiêu, grain, hệ nguồn, ledger, kỳ và tiền tệ đã được chốt.
- [ ] Mỗi trạng thái có đúng đối tượng, field và code list của phiên bản nguồn.
- [ ] Nhãn chuẩn hóa nội bộ được phân biệt với mã trạng thái SAP.
- [ ] Billing lifecycle, posting, approval, reversal, clearing và nạp dữ liệu không bị gộp một trục.
- [ ] Posted fact, Billing worklist và parked list có tập chọn/đầu ra riêng.
- [ ] Dòng gốc/đảo giữ đúng khóa, dấu và ngày; có ca hủy trước posting không sinh FI.
- [ ] Cutoff dữ liệu và thời điểm nghiệp vụ được ghi riêng, có ca đảo khác kỳ.
- [ ] Công nợ quá khứ có ca bù trừ sau ngày khóa sổ và giới hạn nguồn được nêu rõ.
- [ ] Đã đối chiếu tập khóa, số dòng, tổng và phân bổ công ty cùng phạm vi.
- [ ] Nhận lại cùng dữ liệu không thêm dòng hoặc cộng lặp amount.
- [ ] Trạng thái chưa biết có ngoại lệ, chủ xử lý và quyết định công bố rõ ràng.
- [ ] Quyền được thử ở tổng, chi tiết và danh sách ngoại lệ, gồm người không có phạm vi đọc.

## 12. Ghi nhớ

Đừng hỏi “status nào là hợp lệ?” một cách độc lập. Hãy hỏi “đối tượng nào, cho chỉ tiêu nào, tại ngày nào, với bằng chứng gì?”. Kết quả đáng tin gồm số được tính, lý do loại, phần chưa biết và phạm vi người dùng được phép nhìn thấy.

## 13. Tài liệu tham khảo

Các tài liệu dưới đây dùng để tra nghĩa nguồn. Chọn đúng edition/release và đối tượng triển khai; tên field hoặc hành vi ở một API/ứng dụng không tự áp cho nguồn khác.

1. [SAP Help: Billing Document Header](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/cb3caf09bd6749c59f0765981032b74e.html): tra các trường posting, transfer, cancellation và liên kết Accounting của API Billing.
2. [SAP Help: Park Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/3c6ed253913e4608e10000000a174cb4.html): tra sự khác biệt giữa lưu parked và cập nhật số phát sinh khi posting.
3. [SAP Help: Canceling Billing Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html): tra hủy Billing trước/sau posting, chứng từ hủy và nhu cầu bút toán bù.
4. [SAP Help: Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html): tra chỉ báo reversal/reversed, tham chiếu và các thuộc tính dòng kế toán.
5. [SAP Help: Display Line Item Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/ba77e6d5618047c9a306a33441267874.html): tra lựa chọn dòng còn mở/đã bù trừ và ngày khóa sổ khi đối chiếu công nợ.
6. [SAP Help: Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html): tra vòng đời ứng dụng và document flow để đối chiếu trạng thái với các chứng từ liên quan.
