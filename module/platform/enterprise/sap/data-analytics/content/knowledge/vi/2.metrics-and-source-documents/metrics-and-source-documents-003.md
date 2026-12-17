# Nhận diện khóa chứng từ theo hệ thống, công ty và năm

> Số chứng từ nhìn thấy trên báo cáo chưa đủ để xác định một chứng từ SAP. Muốn đối soát, nhận lại dữ liệu và truy về đúng nguồn, phải giữ cả ngữ cảnh hệ thống, phạm vi tổ chức, năm tài chính và cấp chi tiết mà đối tượng nguồn thực sự sử dụng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác lập khóa đầu chứng từ kế toán và khóa dòng trong một phạm vi nguồn đã biết.
- Giải thích vì sao cùng số chứng từ ở công ty, năm, client hoặc hệ thống khác không phải dữ liệu trùng.
- Phân biệt khóa chứng từ kế toán, khóa đối tượng nghiệp vụ, tham chiếu bên ngoài và định danh lượt nạp.
- Thiết kế hồ sơ khóa giữ nguyên định dạng, quan hệ truy nguồn và quy tắc xử lý dữ liệu nhận lại.
- Kiểm chứng số dòng, số chứng từ và số tiền theo đúng phạm vi thay vì chỉ so tổng toàn bộ.

## 1. Bắt đầu từ đối tượng và phạm vi duy nhất

Câu hỏi “khóa của hóa đơn là gì?” chưa đủ rõ để xây dựng một mô hình dữ liệu. Một giao dịch bán hàng có thể đi qua chứng từ bán hàng, chứng từ giao hàng, billing document và journal entry. Những đối tượng này liên quan với nhau, nhưng không có cùng khóa và không được coi là cùng một bản ghi.

Trước khi chọn trường khóa, ghi lại bốn quyết định:

| Quyết định | Câu hỏi cần trả lời | Bằng chứng cần lưu |
|---|---|---|
| Đối tượng nguồn | Đang nhận đầu hóa đơn bán hàng, dòng hóa đơn hay dòng hạch toán? | Tên CDS/API/đối tượng được phép sử dụng, phiên bản và mô tả |
| Ngữ cảnh nguồn | Dữ liệu thuộc hệ thống và client/tenant nào? | Mã nguồn ổn định, ánh xạ kết nối và phạm vi dữ liệu |
| Cấp chi tiết | Một dòng ở đích đại diện cho điều gì? | Phát biểu grain và tập trường phân biệt từng dòng |
| Trạng thái dữ liệu | Đang lưu trạng thái hiện hành, lịch sử ảnh chụp hay nhật ký thay đổi? | Quy tắc duy nhất, cập nhật và nhận lại phù hợp |

Một trường được hiển thị giống nhau không chứng minh rằng hai bản ghi là một. Ngược lại, hai bản ghi có số tiền bằng nhau cũng không chứng minh bị nhận trùng.

### 1.1. Trường hợp chứng từ kế toán FI

Trong phạm vi nguồn phù hợp, SAP xác định chứng từ kế toán bằng **company code, fiscal year và accounting document number**. Số chứng từ không phải một dãy số duy nhất cho mọi công ty và mọi năm. Căn cứ chính thức: [SAP — Document Number Assignment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/7750d7531a4d424de10000000a174cb4.html).

Ví dụ hai đầu chứng từ sau là hai đối tượng hợp lệ khác nhau:

```text
CompanyCode = 1000, FiscalYear = 2026, AccountingDocument = 0000123456
CompanyCode = 2000, FiscalYear = 2026, AccountingDocument = 0000123456
```

Thay `CompanyCode` giống nhau nhưng `FiscalYear` khác nhau cũng có thể tạo ra hai chứng từ khác nhau. Đừng gộp chúng chỉ vì người dùng chỉ nhìn thấy cột “Số chứng từ”.

Trong bài, các tên `CompanyCode`, `FiscalYear`, `AccountingDocument` và `AccountingDocumentItem` là tên trường logic của hợp đồng dữ liệu. Khi triển khai phải ánh xạ sang chính trường được công bố bởi nguồn đã chọn; không giả định tất cả CDS/API đều có đúng cùng tên, cùng bộ khóa hoặc cùng khả năng trích xuất.

### 1.2. Thêm dòng khi grain là dòng

Khóa đầu chứng từ chỉ xác định đầu chứng từ. Nếu một chứng từ có ba dòng được chọn vào tập dữ liệu thì ba dòng này không phải ba bản sao của một đầu chứng từ.

Với loại GL item trong tài liệu API được dẫn, bộ khóa thao tác gồm số chứng từ, công ty, năm tài chính và số dòng. Xem [SAP — JournalEntryGLItem](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/8247ba7cf3344cb6b1092443d10cdebf.html). Đây là bằng chứng cho đối tượng đó, không phải lý do áp bộ khóa này cho mọi projection kế toán.

| Tầng nhận diện | Khóa logic trong ví dụ | Dùng để làm gì? |
|---|---|---|
| Đầu chứng từ | CompanyCode + FiscalYear + AccountingDocument | Tra đúng đầu chứng từ trong nguồn đã xác định |
| Dòng kế toán thao tác | Khóa đầu + AccountingDocumentItem | Phân biệt các dòng của đúng loại đối tượng |
| Dòng phân tích đa nguồn | SourceSystem + SourceClient + SourceObject + khóa dòng | Không va chạm khi hợp nhất nguồn |
| Ảnh lịch sử | Khóa dòng + mốc ảnh/phiên bản ảnh theo thiết kế | Giữ nhiều trạng thái hợp lệ của cùng dòng |

Nếu nguồn phân tích xuất riêng theo ledger hoặc mở rộng thành nhiều loại tiền, grain có thể khác dòng thao tác ở trên. Cần giữ trường ledger hoặc chiều phân biệt thích hợp trong khóa đích khi mỗi giá trị tạo ra một dòng riêng. Không tự đồng nhất số dòng operational với số dòng ledger; phải xem metadata và kiểm tra bản ghi thực tế.

## 2. Hệ thống và client là một phần của ngữ cảnh

Hai hệ thống có thể đều có công ty `1000`, năm `2026`, chứng từ `0000123456`. Nếu chỉ giữ ba trường cuối, việc hợp nhất sẽ làm mất nguồn gốc hoặc ghi đè lên nhau.

Client cũng không phải chi tiết có thể bỏ qua chỉ vì bộ kết nối đang đăng nhập sẵn. SAP mô tả client là phạm vi tự chứa và dữ liệu được xử lý theo client. Xem [SAP — Client](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8fbeed5f2046489696a50ac7fd76f9c6/3e46d953189a424de10000000a174cb4.html?version=2025.002).

Thiết kế ví dụ dùng hai trường:

- `SourceSystem`: tên định danh nguồn ổn định trong danh mục dữ liệu, không phải URL có thể đổi.
- `SourceClient`: client được xác minh của kết nối; với nguồn không công bố client, dùng ngữ cảnh tenant/nguồn tương đương theo hợp đồng, không tự điền một giá trị phỏng đoán.

Có thể dùng một `SourceContextId` thay cho cặp trên nếu danh mục đã bảo đảm ánh xạ duy nhất và có lịch sử thay đổi. Không cần thêm trường trùng lặp một cách máy móc, nhưng phải chứng minh rằng không hai nguồn độc lập cùng bị ánh xạ vào một ngữ cảnh.

### 2.1. Hồ sơ ánh xạ nguồn tối thiểu

| SourceSystem | SourceClient | Vai trò trong ví dụ | Phạm vi được báo cáo |
|---|---|---|---|
| ERP-A | 100 | Nguồn sản xuất của nhóm A | Được chọn khi báo cáo yêu cầu nhóm A |
| ERP-A | 200 | Nguồn kiểm thử, không đưa vào báo cáo sản xuất | Chỉ dùng kiểm tra va chạm khóa |
| ERP-B | 100 | Nguồn sản xuất của nhóm B | Được chọn khi báo cáo yêu cầu nhóm B |

Đây là danh mục giả lập phục vụ học tập. Trong hệ thống thật, không suy rằng `100` luôn là sản xuất hoặc `200` luôn là kiểm thử. Vai trò phải do chủ nguồn xác nhận.

Các kết nối khác nhau cùng đọc một đối tượng ở cùng client không tự tạo thành hai nguồn nghiệp vụ khác nhau. Nếu nhập cùng bản ghi qua hai đường trích xuất và đặt hai `SourceSystem` khác nhau, mô hình có thể tính tiền hai lần. Cần định nghĩa mã nguồn theo danh tính dữ liệu, tách khỏi định danh kênh vận chuyển.

### 2.2. Không thay công ty nguồn bằng công ty tập đoàn

Công ty `1000` tại ERP-A và công ty `1000` tại ERP-B có thể là hai pháp nhân khác nhau; cũng có thể được ánh xạ về cùng một đơn vị báo cáo tập đoàn sau chuyển đổi hệ thống. Cả hai trường hợp đều cần bằng chứng mapping.

Giữ riêng:

```text
SourceCompanyCode = mã ở nguồn, dùng trong khóa chứng từ
ReportingEntity   = mã theo chiều báo cáo hợp nhất
```

Thay toàn bộ `SourceCompanyCode` bằng `ReportingEntity` có thể làm hai chứng từ hợp lệ trở thành một khóa. Ngược lại, có hai khóa nguồn không có nghĩa là được cộng cả hai: khi migration tạo hai bản biểu diễn của cùng nghiệp vụ, phải có quy tắc phạm vi/cutover và đối chiếu được duyệt. Không “sửa” bằng cách bỏ nguồn khỏi khóa.

## 3. Năm tài chính không phải năm trên đồng hồ

`FiscalYear` trong khóa chứng từ kế toán phải lấy từ nguồn hoặc phép dẫn xuất đã được xác nhận theo đúng lịch tài chính. Nó không mặc nhiên bằng:

- Năm hiện tại khi chạy lượt nạp.
- Năm của ngày tạo bản ghi tại kho.
- Năm dương lịch của ngày trên hóa đơn.
- Năm dương lịch của posting date trong mọi cấu hình.

SAP có fiscal year khác calendar year; xem [SAP — Fiscal Year and Calendar Year](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1952d7531a4d424de10000000a174cb4.html?version=2023.latest).

**Ví dụ thiết kế:** một dòng nguồn có `FiscalYear = 2025`, posting date trong đầu năm dương lịch 2026 vì lịch tài chính được cấu hình khác năm dương lịch. Nếu kho tự sửa khóa thành `2026` bằng cách lấy năm của posting date, nó có thể trỏ tới một chứng từ khác hoặc tạo một khóa không tồn tại ở nguồn.

Đây là tình huống giả định minh họa lỗi, không phải bảng quy đổi dùng chung. Bằng chứng cần lấy là fiscal year của chính bản ghi và lịch áp dụng cho công ty/ledger liên quan. Năm dùng lọc báo cáo và năm là thành phần khóa phải được đặt tên rõ; không tái sử dụng một cột `Year` mơ hồ cho cả hai.

### 3.1. Chứng từ đảo có khóa riêng

Khi dữ liệu nguồn có chứng từ gốc và chứng từ đảo, cần giữ cả hai danh tính và quan hệ tham chiếu. Ví dụ:

```text
Gốc: ERP-A / 100 / 1000 / 2026 / 0000123456
Đảo: ERP-A / 100 / 1000 / 2026 / 0000123457
```

Không đổi khóa chứng từ đảo thành khóa chứng từ gốc để “gộp cho tiện”. Một quan hệ như `ReversedAccountingDocument` phải đi cùng đủ ngữ cảnh, gồm năm của đối tượng được tham chiếu nếu nguồn cung cấp. Khi đảo ở năm khác, năm của chứng từ đảo không được tự thế vào năm của chứng từ gốc.

Quan hệ đảo không cho phép bỏ chứng từ gốc khỏi mọi báo cáo. Bộ lọc, mốc thời gian, trạng thái và cách tính số ròng phải được xác định riêng. Khóa trả lời “bản ghi nào”; quy tắc chỉ tiêu trả lời “có tính vào số báo cáo này hay không”.

## 4. Phân biệt khóa với các mã gần giống

| Trường/mã | Ý nghĩa | Vì sao không thay thế khóa nguồn? |
|---|---|---|
| Số hóa đơn nhà cung cấp/khách hàng | Tham chiếu bên ngoài phục vụ nghiệp vụ | Có thể thiếu hoặc trùng giữa đối tác; không xác định đầy đủ chứng từ FI |
| BillingDocument | Danh tính đối tượng billing | Khác đối tượng journal entry, cần quan hệ ánh xạ |
| DocumentType | Phân loại chứng từ | Không tự làm số chứng từ thành duy nhất toàn hệ thống |
| Reference/Assignment/Text | Thông tin tra cứu hoặc gán nghiệp vụ | Không có bằng chứng duy nhất và bất biến cho mọi bản ghi |
| LoadId/BatchId | Lượt vận chuyển dữ liệu | Nhận lại cùng chứng từ tạo lượt nạp khác nhưng không tạo chứng từ mới |
| MessageId/EventId | Danh tính thông điệp/sự kiện theo hợp đồng | Một chứng từ có thể phát sinh nhiều thông điệp; một thông điệp có thể chứa nhiều dòng |
| SurrogateKey ở kho | Mã kỹ thuật do kho cấp | Phải duy trì ánh xạ về khóa nguồn, không tự giải quyết thiếu khóa |

### 4.1. Không áp khóa FI cho mọi “hóa đơn”

Tài liệu [SAP — Billing Document Header](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/cb3caf09bd6749c59f0765981032b74e.html) phân biệt `BillingDocument` là khóa đối tượng billing với các thuộc tính liên quan kế toán. Vì vậy, không nối billing với FI bằng cách coi hai số chứng từ là cùng một trường.

Một hồ sơ ánh xạ phải nêu:

1. Khóa nguồn của billing header/item theo API hoặc CDS được dùng.
2. Trường/association nào cung cấp liên kết sang journal entry.
3. Ngữ cảnh công ty, năm tài chính, nguồn và cấp dòng cần cho phía FI.
4. Số lượng quan hệ dự kiến và trường hợp chưa hạch toán hoặc quan hệ không một-một.

Nếu một hóa đơn chưa tạo journal entry thì khóa FI chưa có không đồng nghĩa hóa đơn không tồn tại. Không tạo `AccountingDocument = 0` để lấp trường trống rồi dùng nó làm khóa chung cho mọi dòng chưa hạch toán.

### 4.2. Khóa nghiệp vụ không phải danh tính lượt giao

Ba tình huống phải xử lý khác nhau:

| Tình huống | Danh tính dòng | Nội dung nhận lại | Hành vi mong đợi của tập hiện hành |
|---|---|---|---|
| Gửi lại đúng dữ liệu | Giống nhau | Giống nhau | Không tăng số dòng/số tiền |
| Cập nhật hợp lệ | Giống nhau | Khác theo thứ tự/phiên bản nguồn hợp lệ | Cập nhật trạng thái theo hợp đồng nguồn, không tự tạo dòng mới |
| Hai giao dịch hợp lệ | Khác ít nhất một thành phần khóa có nghĩa | Có thể cùng số tiền và ngày | Giữ cả hai nếu cùng thuộc phạm vi báo cáo |

Nếu không biết thứ tự cập nhật hoặc ngữ nghĩa bản ghi xóa, chưa đủ điều kiện tự chọn bản mới nhất bằng giờ đến kho. Dừng công bố phần dữ liệu bị ảnh hưởng và ghi nhận thiếu bằng chứng. Tính duy nhất của khóa là cần thiết nhưng không thay cho thiết kế xử lý delta.

## 5. Bảo toàn định dạng và thiết kế hợp đồng khóa

### 5.1. Mã chứng từ là định danh, không phải số để tính

Trong hợp đồng minh họa, `AccountingDocument` được lưu như chuỗi mười ký tự và dòng là chuỗi ba ký tự. Các độ dài này là quy ước của bộ dữ liệu ví dụ, phải được kiểm tra lại với metadata nguồn trước khi áp dụng.

```text
Giá trị chuẩn của ví dụ: "0000123456", "001"
Giá trị hiển thị có thể gặp: "123456", "1"
```

Không ép mã về số nguyên chỉ để làm đẹp màn hình. Cũng không thêm số 0 cho mọi chuỗi mà chưa biết domain, độ dài và quy tắc chuyển đổi. SAP có các cơ chế chuyển đổi định dạng trong/ngoài; ví dụ [SAP — Using the Conversion Exit](https://help.sap.com/docs/r/70396d7dec4c4f19b9ca3b2e47559d12/7.51.12/en-US/4ebd10e31041389ee10000000a421937.html) mô tả ALPHA cho hiển thị. Đây không phải chỉ dẫn rằng mọi identifier của SAP đều dùng ALPHA.

Giữ giá trị gốc để đối chiếu; nếu tạo canonical value thì ghi quy tắc chuyển đổi và kiểm tra khả năng truy ngược. Nhãn hiển thị và giá trị dùng nối không nên bị trộn thành một cột duy nhất. Quy tắc khử trùng phải so giá trị canonical theo đúng hợp đồng nguồn, không so hai chuỗi hiển thị đã bị cắt ngắn.

### 5.2. Mẫu hồ sơ khóa cho tập hiện hành

```json
{
  "dataset": "RevenueLineCurrent_Training",
  "grain": "one selected operational accounting item per source context",
  "sourceObject": "FI_OPERATIONAL_ITEM",
  "sourceContext": ["SourceSystem", "SourceClient"],
  "headerIdentity": [
    "SourceSystem", "SourceClient", "SourceObject",
    "CompanyCode", "FiscalYear", "AccountingDocument"
  ],
  "rowIdentity": [
    "SourceSystem", "SourceClient", "SourceObject",
    "CompanyCode", "FiscalYear", "AccountingDocument", "AccountingDocumentItem"
  ],
  "identityFormat": "source-approved canonical strings; retain raw values",
  "currentStateRule": "one current row per rowIdentity",
  "replayRule": "same source state does not create another current row",
  "missingIdentityRule": "reject from published current state and investigate",
  "traceability": "retain source identity and approved source-navigation mapping"
}
```

`FI_OPERATIONAL_ITEM` là nhãn học tập cho loại đối tượng, không phải tên CDS/API có thật. Hồ sơ khi triển khai phải bổ sung tên nguồn được phát hành, edition/release, hợp đồng cập nhật và người xác nhận.

Một hash có thể làm khóa kỹ thuật ngắn hơn, nhưng đầu vào của hash vẫn phải là tuple đầy đủ, tuần tự và được mã hóa không nhập nhằng. Lưu tuple gốc để điều tra, quản trị phiên bản quy tắc và xử lý va chạm nếu phát hiện. Hash không “khôi phục” một company code đã bị bỏ trước đó.

## 6. Sản phẩm mẫu: đối soát tám dòng có số chứng từ trùng nhau

### 6.1. Dữ kiện đầu vào

Bảng sau là dữ liệu giả lập đã chuẩn hóa dấu cho **các dòng doanh thu được chọn**. Đây không phải toàn bộ journal entry cân bằng Nợ/Có. Đơn vị của mọi giá trị là triệu VND; không trộn tiền tệ trong bài toán này. `SourceObject` của tất cả dòng là `FI_OPERATIONAL_ITEM`.

| Dòng | Nguồn | Client | Công ty | Năm TC | Chứng từ | Dòng CT | Doanh thu có dấu |
|---|---|---|---|---|---|---|---:|
| L1 | ERP-A | 100 | 1000 | 2026 | 0000123456 | 001 | +120 |
| L2 | ERP-A | 100 | 1000 | 2026 | 0000123456 | 002 | +30 |
| L3 | ERP-A | 100 | 2000 | 2026 | 0000123456 | 001 | +80 |
| L4 | ERP-A | 100 | 1000 | 2025 | 0000123456 | 001 | +60 |
| L5 | ERP-B | 100 | 1000 | 2026 | 0000123456 | 001 | +40 |
| L6 | ERP-A | 200 | 1000 | 2026 | 0000123456 | 001 | +25 |
| L7 | ERP-A | 100 | 1000 | 2026 | 0000123457 | 001 | -120 |
| L8 | ERP-A | 100 | 1000 | 2026 | 0000123457 | 002 | -30 |

Trong dữ liệu ví dụ, đầu chứng từ `0000123457` tại ERP-A/client 100/công ty 1000/năm 2026 là chứng từ đảo của `0000123456` trong cùng ngữ cảnh. Hai dòng L7, L8 bù các dòng doanh thu L1, L2; không đổi khóa của chúng thành L1, L2.

Lượt giao đầu chứa L1–L8. Lượt giao sau gửi lại L1 với cùng toàn bộ giá trị nguồn. Kho cần lưu tám dòng hiện hành sau cả hai lượt, không phải chín. Đây là kiểm thử nhận lại trong bộ dữ liệu tĩnh đã biết, không quy định cách đọc delta cho một kết nối SAP cụ thể.

Yêu cầu báo cáo sản xuất:

- Chỉ lấy ERP-A/client 100 và ERP-B/client 100.
- Chỉ lấy `FiscalYear = 2026`.
- Giữ đủ chứng từ gốc và đảo theo tập dữ kiện đã cung cấp.
- Đối chiếu theo nguồn và công ty, không chỉ số tổng.

### 6.2. Kiểm tra khóa trước khi tính tiền

L1 và L2 cùng đầu chứng từ nhưng là hai dòng khác nhau. L1 và L3 khác công ty. L1 và L4 khác năm. L1 và L5 khác hệ thống. L1 và L6 khác client. Tất cả đều khác danh tính dòng.

Khóa đầy đủ của L1 trong hợp đồng mẫu:

```text
(ERP-A, 100, FI_OPERATIONAL_ITEM, 1000, 2026, 0000123456, 001)
```

Khóa của L5 chỉ khác `SourceSystem`, nhưng đó là khác biệt có ý nghĩa. Không được thay một bản ghi bằng bản còn lại.

Sau nhận lại L1:

| Phép kiểm | Kết quả mong đợi | Ý nghĩa |
|---|---:|---|
| Số bản giao vật lý cộng hai lượt | 9 | Có một bản giao lại, chưa phải số dòng nghiệp vụ |
| Số danh tính dòng đầy đủ | 8 | Tập hiện hành không nhân thêm L1 |
| Số đầu chứng từ đầy đủ trong toàn mẫu | 6 | L1/L2 và L7/L8 lần lượt thuộc chung đầu |
| Dòng thuộc phạm vi báo cáo | 6 | Loại L4 vì năm, L6 vì client |
| Đầu chứng từ trong phạm vi báo cáo | 4 | Phân biệt nguồn/công ty và chứng từ đảo |

Nếu khóa chỉ là `AccountingDocument + AccountingDocumentItem`, tám dòng trong mẫu bị gom thành bốn nhóm khóa. Dùng một phép “giữ dòng cuối” sau đó có thể cho ra nhiều kết quả tiền khác nhau tùy thứ tự nhận. Kết quả không có quyền được gọi là số đối soát, dù tình cờ trùng một tổng mong đợi.

### 6.3. Kết quả báo cáo sản xuất hoàn chỉnh

| Nguồn/client | Công ty | Dòng được chọn | Doanh thu ròng, triệu VND |
|---|---|---|---:|
| ERP-A / 100 | 1000 | L1, L2, L7, L8 | 120 + 30 - 120 - 30 = 0 |
| ERP-A / 100 | 2000 | L3 | 80 |
| ERP-B / 100 | 1000 | L5 | 40 |
| **Tổng** | | **6 dòng** | **120** |

Sản phẩm bàn giao của ví dụ gồm hợp đồng khóa ở mục 5, bảng kết quả này, danh sách L4/L6 bị loại kèm lý do, kiểm thử nhận lại và quan hệ đảo có đủ ngữ cảnh. Không chỉ bàn giao một ảnh dashboard ghi “120”.

### 6.4. Ba quyết định thiết kế và lý do

1. **Giữ nguồn/client trong danh tính.** Nhờ đó L1, L5 và L6 không ghi đè nhau. Phạm vi báo cáo vẫn được chọn riêng, để không vô tình cộng dữ liệu kiểm thử.
2. **Giữ dòng khi lưu fact dòng.** L1 và L2 phải cùng tồn tại. Muốn đếm chứng từ thì tổng hợp theo khóa đầu đầy đủ, không lấy số dòng fact làm số chứng từ.
3. **Tách nhận lại khỏi chứng từ đảo.** L1 gửi lại không tạo doanh thu mới, còn L7/L8 là dòng nguồn khác mang giá trị âm hợp lệ. Gộp cả hai loại thành “duplicate” sẽ làm sai số ròng.

### 6.5. Nhánh ngoại lệ: thiếu năm tài chính

Giả sử một bản giao giống L1 nhưng `FiscalYear` bị thiếu. Không được điền `2026` vì đó là năm đang làm báo cáo: bản giao có thể thuộc chứng từ L4 năm 2025.

Xử lý của hợp đồng mẫu:

1. Giữ bản giao ở khu vực kiểm tra với định danh vận chuyển và lý do thiếu trường.
2. Không đưa nó vào tập hiện hành đã công bố, không cho nó ghi đè L1 hoặc L4.
3. Xác minh năm từ nguồn được phép; nhận lại bản đầy đủ theo quy tắc nguồn.
4. Báo rõ bản giao chưa xác định, phạm vi bị ảnh hưởng và điều kiện để công bố lại.

Không mặc định dòng này có tiền bằng 0 và không coi báo cáo là hoàn chỉnh chỉ vì tổng của sáu dòng hợp lệ vẫn là 120.

## 7. Luồng kiểm chứng khóa từ nguồn đến báo cáo

```mermaid
flowchart TD
    A["Xác định đối tượng và grain"] --> B["Xác minh hệ thống và client nguồn"]
    B --> C["Đọc bộ khóa từ hợp đồng nguồn"]
    C --> D["Chuẩn hóa định dạng có bằng chứng"]
    D --> E{"Đủ mọi thành phần khóa?"}
    E -->|Không| F["Giữ riêng bản giao lỗi và điều tra"]
    E -->|Có| G["So danh tính và phiên bản nguồn"]
    G --> H["Cập nhật đúng tập hiện hành"]
    H --> I["Lọc phạm vi rồi đối soát dòng và tiền"]
    I --> J["Truy ngược nguồn trong phạm vi quyền"]
```

Các điểm kiểm tra không dừng ở bước “khóa không null”. Một tuple đầy đủ nhưng ánh xạ sai nguồn vẫn là một khóa sai. Một tuple duy nhất nhưng đã mất dòng do chọn “bản cuối” ở bước trước cũng không chứng minh dữ liệu đầy đủ.

### 7.1. Truy vấn kiểm tra trên tập hiện hành

Đoạn SQL minh họa dùng bảng giả định `RevenueLineCurrent` với các cột trong hồ sơ mẫu. Đây là kiểm tra dữ liệu đích sau áp dụng quy tắc cập nhật, không phải truy vấn trực tiếp vào SAP và không dùng để chạy thao tác ghi.

```sql
SELECT
    SourceSystem, SourceClient, SourceObject,
    CompanyCode, FiscalYear, AccountingDocument, AccountingDocumentItem,
    COUNT(*) AS RowCount
FROM RevenueLineCurrent
GROUP BY
    SourceSystem, SourceClient, SourceObject,
    CompanyCode, FiscalYear, AccountingDocument, AccountingDocumentItem
HAVING COUNT(*) > 1;
```

Kỳ vọng: không có dòng kết quả. Nhưng phải thêm phép so danh sách khóa với nguồn trong phạm vi kiểm chứng: “không có duplicate” vẫn có thể xảy ra khi một nửa dữ liệu chưa được nạp.

Truy vấn tổng hợp minh họa cho báo cáo mẫu:

```sql
SELECT
    SourceSystem, SourceClient, CompanyCode,
    COUNT(*) AS SelectedLineCount,
    SUM(SignedRevenueMillionVND) AS RevenueMillionVND
FROM RevenueLineCurrent
WHERE FiscalYear = '2026'
  AND (
      (SourceSystem = 'ERP-A' AND SourceClient = '100')
      OR (SourceSystem = 'ERP-B' AND SourceClient = '100')
  )
GROUP BY SourceSystem, SourceClient, CompanyCode;
```

Kết quả phải có ba nhóm đúng như mục 6.3. Người triển khai phải dùng cơ chế phân quyền thực tế của mô hình và nguồn; điều kiện SQL mẫu không phải cơ chế bảo mật thay thế.

### 7.2. Truy nguồn và phân quyền

Khi người dùng chọn chứng từ `0000123456`, yêu cầu điều hướng phải xác định đúng nguồn, client, công ty, năm và cấp đối tượng. Không lấy phần số đang hiển thị rồi mở bất kỳ kết quả tìm được đầu tiên.

Tuy nhiên, biết khóa không cấp quyền đọc chứng từ. Kiểm tra quyền ở phía phục vụ dữ liệu/ứng dụng nguồn, không chỉ ẩn nút trên story. Ca nghiệm thu cần có người dùng được phép và người dùng ngoài phạm vi; mã nguồn và khóa phải truy đúng, đồng thời dữ liệu không được lộ khi bị từ chối.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng số chứng từ làm khóa toàn tập đoàn | Chứng từ khác công ty/năm/nguồn ghi đè nhau | Lập tuple theo metadata và ngữ cảnh nguồn; kiểm thử các cặp L1/L3/L4/L5/L6 |
| Dùng khóa đầu cho fact dòng | L2 bị mất vì chung đầu với L1 | Thêm trường phân biệt dòng đúng loại nguồn; đếm đầu và dòng riêng |
| Gắn `LoadId` vào danh tính nghiệp vụ hiện hành | Nhận lại L1 thành dòng mới, cộng tiền hai lần | Tách danh tính vận chuyển và danh tính dòng; quy định nhận lại có bằng chứng |
| Lấy năm chạy nạp làm `FiscalYear` | Chứng từ lịch sử hoặc lịch tài chính khác năm bị trỏ sai | Giữ fiscal year nguồn; chỉ dẫn xuất khi có quy tắc đã xác nhận |
| Ép mã sang số rồi bỏ giá trị gốc | Khó nối/truy nguồn, không biết chuyển đổi đã áp dụng | Lưu mã theo hợp đồng chuỗi; tách raw, canonical và display khi cần |
| Ghép billing number trực tiếp với accounting number | Tạo quan hệ giả hoặc bỏ hóa đơn chưa hạch toán | Dùng trường/association liên kết được công bố và kiểm tra cardinality |
| Đổi company code nguồn sang mã tập đoàn ngay trong khóa | Hai khóa độc lập có thể va chạm sau mapping | Bảo toàn công ty nguồn; bổ sung chiều `ReportingEntity` riêng |
| Xóa chứng từ đảo như một duplicate | Doanh thu ròng sai dù nạp không trùng | Giữ khóa đảo và quan hệ với gốc; kiểm tra dấu và phạm vi thời gian |

## 9. Bài thực hành

### Bài 1. Tìm thành phần bị thiếu

Có ba dòng trong cùng hệ thống ERP-X/client 100, cùng đối tượng dòng FI:

| Công ty | Năm TC | Số CT | Dòng | Doanh thu, triệu VND |
|---|---|---|---|---:|
| 1000 | 2026 | 0000005001 | 001 | 15 |
| 2000 | 2026 | 0000005001 | 001 | 20 |
| 1000 | 2025 | 0000005001 | 001 | 9 |

Hệ thống đích đang dùng `Số CT + Dòng` làm khóa. Nêu số dòng hợp lệ, khóa đề xuất và hai ca kiểm thử chứng minh vì sao không được gộp.

### Bài 2. Nhận lại và đảo

Trong ERP-X/client 100/công ty 1000/năm 2026, chứng từ `0000006001` có một dòng doanh thu `001`, giá trị +50 triệu VND. Chứng từ đảo `0000006002` có dòng `001`, giá trị -50 triệu VND và tham chiếu chứng từ gốc. Cả hai đều thuộc phạm vi báo cáo. Sau nạp thành công, hệ thống gửi lại dòng +50 với cùng giá trị nguồn.

Xác định số bản giao, số dòng hiện hành, số đầu chứng từ và doanh thu ròng. Nêu hai thông tin phải kiểm chứng để không bỏ nhầm chứng từ đảo.

### Bài 3. Ngoại lệ năm và định dạng

Một dòng đến từ ERP-Y/client 100, công ty 3000, số hiển thị `845`, dòng hiển thị `1`, posting date `2026-02-03`; trường fiscal year bị thiếu. Metadata và quy tắc chuyển đổi identifier chưa được nhóm nguồn bàn giao.

Thiết kế cách tiếp nhận an toàn. Nêu những trường nào chưa được tự điền, bằng chứng nào cần bổ sung và điều kiện đưa dòng vào tập hiện hành.

### Bài 4. Thiết kế khóa cho hai cấp dữ liệu

Nguồn đã được xác minh là ERP-Z/client 100. Một đối tượng billing header có khóa nguồn `BillingDocument`; một đối tượng GL item có khóa thao tác `CompanyCode + FiscalYear + AccountingDocument + AccountingDocumentItem`. Nguồn có association được phát hành từ billing sang journal entry; không cam kết mọi billing đều đã hạch toán.

Bàn giao một hồ sơ ngắn gồm khóa hai tập đích, thông tin mapping cần giữ và bốn tiêu chí nghiệm thu bao phủ tính duy nhất, quan hệ, thiếu FI và truy nguồn có quyền. Không tự giả định hai số chứng từ bằng nhau.

## 10. Câu hỏi tự kiểm tra

1. Vì sao cùng `AccountingDocument` trong hai company code chưa phải duplicate?
2. Một `LoadId` mới có chứng minh có chứng từ mới không? Khi nào lưu nhiều phiên bản cùng khóa là hợp lệ?
3. Vì sao có `CompanyCode + FiscalYear + AccountingDocument` vẫn chưa đủ cho fact dòng?
4. Có thể thay fiscal year bằng năm của posting date trong mọi hệ thống SAP không?
5. Nếu tổng tiền khớp nhưng thiếu một công ty và thừa một công ty khác với cùng số tiền, phép kiểm khóa cần thay đổi thế nào?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

**Bài 1.** Có ba dòng hợp lệ, không phải một. Với đối tượng đã mô tả, khóa đích gồm ngữ cảnh ERP-X/client 100, loại đối tượng, company code, fiscal year, số chứng từ và số dòng. Ca 1 giữ nguyên năm/số/dòng nhưng thay công ty, kỳ vọng hai dòng cùng tồn tại. Ca 2 giữ nguyên công ty/số/dòng nhưng thay năm, cũng phải cùng tồn tại. Tổng của cả ba trong phạm vi mẫu là 44 triệu VND, nhưng kiểm tra tổng không thay kiểm tra ba tuple.

**Bài 2.** Có ba bản giao vật lý nhưng hai dòng hiện hành và hai đầu chứng từ. Doanh thu ròng là `50 - 50 = 0` triệu VND; replay +50 không làm thành 50. Cần kiểm tra khóa độc lập của chứng từ đảo và quan hệ tham chiếu đúng gốc, đồng thời dấu và phạm vi báo cáo theo dữ kiện. Không chọn loại bản ghi bằng cách so riêng số tiền tuyệt đối.

**Bài 3.** Giữ bản giao nguyên trạng kèm nguồn/kênh và lý do chưa đủ khóa; chưa công bố hay merge vào tập hiện hành. Không tự đặt năm 2026, không tự biến `845` thành một độ dài bất kỳ và không mặc định dòng là định dạng của đối tượng khác. Bổ sung metadata khóa, quy tắc canonical và fiscal year có căn cứ từ nguồn/lịch áp dụng. Chỉ đưa vào tập hiện hành khi định danh đầy đủ, chuyển đổi được kiểm chứng, không mâu thuẫn dòng đã có và xử lý cập nhật đúng hợp đồng.

**Bài 4.** Một hồ sơ trả lời đủ yêu cầu có thể ghi hai tuple sau. `BILLING_HEADER` và `FI_GL_ITEM` là nhãn phân loại trong hồ sơ mẫu, không phải tên API/CDS thật:

- Billing header: `(SourceSystem=ERP-Z, SourceClient=100, SourceObject=BILLING_HEADER, BillingDocument)`.
- GL item: `(SourceSystem=ERP-Z, SourceClient=100, SourceObject=FI_GL_ITEM, CompanyCode, FiscalYear, AccountingDocument, AccountingDocumentItem)`.

Mapping giữ nguyên khóa billing, bộ khóa FI liên quan được association nguồn cung cấp, trạng thái đã/chưa hạch toán, cardinality đã xác minh và mốc kiểm chứng. Khi liên kết chỉ đến đầu FI, không tự bổ sung một item number để giả lập quan hệ dòng. Lý do là hai tập có grain khác nhau; tên hoặc số chứng từ giống nhau không tạo thành quan hệ hợp lệ.

| Tiêu chí nghiệm thu | Cách kiểm tra | Kết quả phải có |
|---|---|---|
| Duy nhất đúng grain | Nhận lại cùng một billing và một GL item; thêm một GL item khác dòng trong cùng đầu FI | Bản nhận lại không tăng số dòng hiện hành; item khác dòng vẫn tồn tại; tập billing vẫn chỉ có một header cho khóa đó |
| Quan hệ đúng nguồn | Đối chiếu các cặp khóa với association và cardinality được nguồn công bố | Không nối bằng việc so hai cột số; không tạo liên kết chéo công ty/năm; tổng fact không tăng do nhân dòng ngoài thiết kế |
| Billing chưa có FI | Chọn một billing được xác nhận chưa hạch toán | Billing còn tồn tại với trạng thái chưa liên kết; không sinh journal entry giả hay đặt số FI bằng `0` |
| Truy nguồn có quyền | Dùng một tài khoản được phép và một tài khoản bị từ chối đối với cùng khóa nguồn | Tài khoản được phép đến đúng nguồn/đối tượng; tài khoản bị từ chối không nhận chi tiết ngoài phạm vi, kể cả khi biết khóa |

Các kết quả trên là kỳ vọng của hồ sơ mẫu, không phải bằng chứng đã chạy trên một tenant thật. Khi triển khai phải ghi mốc thực hiện, kết quả quan sát, người xác nhận và khoảng trống còn mở; không đánh dấu đạt chỉ vì đã định nghĩa tuple.

</details>

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

**Câu 1.** Số chứng từ kế toán chỉ có ý nghĩa nhận diện cùng công ty và năm trong ngữ cảnh nguồn tương ứng. Hai công ty là hai đối tượng có thể hợp lệ độc lập; loại một dòng sẽ làm mất nghiệp vụ.

**Câu 2.** Không. `LoadId` là định danh vận chuyển; nhận lại cùng bản ghi có thể mang `LoadId` khác. Nhiều phiên bản cùng khóa nghiệp vụ hợp lệ khi tập đích chủ đích lưu lịch sử, có thêm mốc/phiên bản theo grain và quy tắc không đếm mọi phiên bản như trạng thái hiện hành.

**Câu 3.** Bộ đó xác định đầu chứng từ; một đầu có thể có nhiều dòng. Fact dòng phải có trường phân biệt dòng của đúng đối tượng và các chiều bổ sung nếu projection nguồn tạo thêm độ chi tiết.

**Câu 4.** Không. Lịch tài chính có thể khác lịch dương; năm hiện diện ở khóa phải có căn cứ từ nguồn hoặc quy tắc được xác nhận. Calendar year nên là chiều thời gian riêng khi báo cáo cần.

**Câu 5.** So tập khóa và số tiền theo nguồn/client/công ty/năm/phạm vi quyền, không chỉ tổng cuối. Số tiền triệt tiêu có thể che một nhóm bị mất và một nhóm không hợp lệ; kiểm tra thiếu/thừa danh tính sẽ phát hiện điều đó.

</details>

## 12. Checklist nghiệm thu hồ sơ khóa

- [ ] Đã nêu đối tượng nguồn, phiên bản/edition liên quan và grain của tập đích.
- [ ] Đã xác minh mã nguồn và client/tenant, không suy theo tên kết nối tùy ý.
- [ ] Đã lấy đủ khóa từ hợp đồng nguồn, phân biệt đầu, dòng và projection theo ledger nếu có.
- [ ] Đã giữ company code nguồn riêng với chiều pháp nhân báo cáo.
- [ ] Đã giữ fiscal year có căn cứ, không lấy năm chạy nạp để điền thiếu.
- [ ] Đã ghi quy tắc raw/canonical/display và kiểm thử định dạng identifier.
- [ ] Đã có ca cùng số nhưng khác công ty, năm, client và hệ thống.
- [ ] Đã tách replay khỏi giao dịch hợp lệ khác và khỏi chứng từ đảo.
- [ ] Đã đối chiếu số khóa, số dòng và số tiền theo các nhóm có ý nghĩa.
- [ ] Đã xác minh quan hệ billing–FI mà không giả định hai số bằng nhau.
- [ ] Đã quy định xử lý bản giao thiếu khóa và điều kiện công bố lại.
- [ ] Đã kiểm tra truy về đúng nguồn và từ chối người ngoài phạm vi quyền.

## 13. Ghi nhớ

Bộ khóa tốt không phải bộ có ít cột nhất. Nó phải xác định đúng một đối tượng ở đúng grain, không làm hai giao dịch hợp lệ ghi đè nhau, không nhân thêm khi gửi lại và đủ thông tin cho người có quyền tìm về nguồn. Khi nguồn hoặc projection thay đổi, phải kiểm tra lại hợp đồng khóa thay vì giữ nguyên một công thức ghép số đã quen dùng.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu SAP chính thức đã dùng để xác định các phân biệt trong bài. Khi làm thật, chọn đúng tài liệu cho edition/release và metadata của đối tượng được phép sử dụng; ví dụ trong bài không xác nhận quyền truy cập bảng hay khả năng extraction của một CDS cụ thể.

1. [SAP — Document Number Assignment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/7750d7531a4d424de10000000a174cb4.html): phạm vi duy nhất của số chứng từ kế toán theo công ty và năm tài chính.
2. [SAP — JournalEntryGLItem](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/8247ba7cf3344cb6b1092443d10cdebf.html): bộ khóa dòng GL trong API được mô tả, tránh nhầm khóa đầu với khóa dòng.
3. [SAP — Billing Document Header](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/cb3caf09bd6749c59f0765981032b74e.html): phân biệt khóa billing và thông tin journal entry liên quan.
4. [SAP — Client](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8fbeed5f2046489696a50ac7fd76f9c6/3e46d953189a424de10000000a174cb4.html?version=2025.002): ngữ cảnh client và phạm vi xử lý dữ liệu trong SAP.
5. [SAP — Fiscal Year and Calendar Year](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1952d7531a4d424de10000000a174cb4.html?version=2023.latest): lý do không đồng nhất fiscal year với năm dương lịch trong mọi cấu hình.
6. [SAP — Using the Conversion Exit](https://help.sap.com/docs/r/70396d7dec4c4f19b9ca3b2e47559d12/7.51.12/en-US/4ebd10e31041389ee10000000a421937.html): phân biệt biểu diễn bên trong/bên ngoài và xử lý hiển thị với conversion exit phù hợp.
