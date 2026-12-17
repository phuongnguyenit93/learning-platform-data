# Phân biệt CDS dùng cho đọc dữ liệu, phân tích và trích xuất

> Chọn CDS theo hợp đồng tiêu thụ cần chứng minh: đọc những dòng nào, tính chỉ tiêu bằng cơ chế nào, hay chuyển dữ liệu ra ngoài và giữ đúng trạng thái qua các lượt nạp. Một CDS trả được số liệu trong màn hình xem trước chưa chứng minh nó là analytical query, là nguồn extraction được hỗ trợ, hoặc có delta phù hợp với kết nối dự kiến.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt đầu ra của đọc dữ liệu, phân tích và trích xuất bằng grain, khóa, ngữ nghĩa và cơ chế thực thi.
- Lập ma trận khả năng tiêu thụ của một CDS theo edition, release, trạng thái phát hành và đường truy cập thực tế.
- Đối chiếu kết quả query tổng hợp với dòng nguồn mà không biến dòng tổng thành bản ghi chi tiết giả.
- Thiết kế ca thử full load, nhận lại và thay đổi dữ liệu theo đúng hợp đồng nguồn–đích.
- Tách quyền của người xem báo cáo khỏi quyền tài khoản tích hợp và kiểm chứng lại quyền tại hệ thống đích.

## 1. Ba nhu cầu có thể dùng chung dữ liệu nhưng không chung điều kiện nghiệm thu

Một nhóm nghiệp vụ nói: “Lấy doanh thu từ CDS sang báo cáo”. Câu này chưa đủ để chọn đối tượng. Có ít nhất ba sản phẩm khác nhau:

| Sản phẩm cần bàn giao | Câu hỏi chính | Bằng chứng kết quả |
|---|---|---|
| Danh sách dòng chứng từ phục vụ kiểm tra | Mỗi dòng là gì, khóa nào nhận diện nó, điều kiện nào giữ hoặc loại dòng? | Tập khóa, số dòng, trường dữ liệu và quyền truy cập |
| Báo cáo phân tích theo công ty, kỳ và tiền tệ | Chỉ tiêu được tính thế nào trong ngữ cảnh truy vấn? | Tham số, chiều, công thức, dấu, đơn vị và giá trị tổng hợp |
| Tập dữ liệu được nạp vào kho | Tập nào đã được chuyển, bản nào là hiện hành và thay đổi nào chưa được nhận? | Phạm vi nguồn, khóa đích, trạng thái lượt nạp, mốc đối chiếu và xử lý nhận lại |

Cùng một người dùng có thể cần cả ba. Khi đó phải ghi ba hợp đồng liên kết với nhau, không dùng một ảnh màn hình để nghiệm thu tất cả.

**Đọc được** chỉ là một quan sát về một đường truy cập, một danh tính và một thời điểm. **Phù hợp để phân tích** còn liên quan tới ý nghĩa phép tính. **Được hỗ trợ để trích xuất** còn cần đúng giao diện, khả năng nguồn và cơ chế chuyển dữ liệu. Đây là ba trục để đánh giá, không phải ba ngăn tuyệt đối loại trừ nhau.

Ví dụ, một đối tượng có thể vừa phù hợp làm nguồn đọc vừa được hỗ trợ cho extraction. Ngược lại, một query hiển thị doanh thu rất đúng vẫn có thể không phải nguồn đọc bằng ABAP SQL hoặc nguồn nạp chi tiết cho kho. Không suy khả năng sau từ khả năng trước.

## 2. Nhìn ba hợp đồng từ phía người tiêu thụ

### 2.1. Đọc dữ liệu: bảo toàn tập dòng và ý nghĩa của từng trường

Trong bài này, “đọc dữ liệu” là lấy trường và dòng qua một giao diện được phép để phục vụ một tác vụ cụ thể. Đó có thể là chương trình ABAP, dịch vụ đã công bố hoặc một công cụ xem dữ liệu được cấp quyền. Các đường này không mặc nhiên có cùng khả năng và cùng phạm vi.

Hợp đồng đọc tối thiểu cần trả lời:

1. Mỗi dòng đại diện cho đầu chứng từ, item, dòng hạch toán hay quan hệ tham chiếu?
2. Khóa đầy đủ gồm thành phần nào, có cần nguồn, client, công ty, năm, ledger và item không?
3. Đọc bằng giao diện gì, tên kỹ thuật nào và ngữ cảnh phát hành nào?
4. Những điều kiện nào được áp dụng trước khi trả dữ liệu?
5. Dữ liệu đang là số nguyên tệ, số tiền tệ công ty hay số quy đổi?
6. Người gọi có được thấy cả trường nhạy cảm và tất cả công ty trong yêu cầu không?

Một truy vấn trả sáu dòng không chứng minh có sáu sự kiện kinh doanh độc lập. Phép ghép có thể nhân dòng; một chứng từ cũng có nhiều dòng hạch toán. Cần kiểm grain trước khi cộng.

Theo tài liệu mô hình entity của SAP, persistent entity và transient entity có cơ chế khác nhau. Nhóm persistent có thể có database artifact và được dùng làm nguồn qua ABAP SQL, trong khi transient entity không có khả năng đó như một quy tắc chung. Vì vậy cần kiểm loại entity thực tế, không suy từ chữ “view”. [SAP — Entity Modeling](https://help.sap.com/docs/abap-cloud/abap-data-models/entity-modeling).

### 2.2. Phân tích: giá trị là kết quả của ngữ cảnh tính toán

Khi tiêu thụ phân tích, một ô “doanh thu 155” là kết quả của tập lựa chọn và phép tính. Người kiểm phải biết:

- Chọn công ty, năm/kỳ, trường ngày, ledger và trạng thái nào.
- Measure lấy từ trường nào, quy tắc dấu ra sao.
- Chiều nào nằm trên hàng/cột, chiều nào đã được tổng hợp đi.
- Tiền tệ, đơn vị, hệ số hiển thị và quy tắc quy đổi.
- Công thức là tổng các amount, tỷ lệ của các tổng hay một phép tổng hợp đặc biệt.
- Quyền của người chạy làm tập dữ liệu hữu hiệu nhỏ lại thế nào.

**Cube/provider và analytical query không phải một tên gọi thay thế cho nhau.** Provider cung cấp mô hình phân tích; query xác định cách tiêu thụ phân tích. Cũng không được coi một `GROUP BY` tự viết là đã tái hiện mọi hành vi của analytical runtime.

SAP mô tả CDS analytical projection query hiện đại là transient, được xử lý bởi ABAP Analytical Engine và công bố qua InA. Không truy cập loại này bằng ABAP SQL như một bảng nguồn. Phải nhận diện đúng kiểu query của release đang dùng; không áp quy tắc tên kỹ thuật của query đời cũ cho mọi query mới. [SAP — CDS Analytical Projection View](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-analytical-projection-view?locale=en-US&state=PRODUCTION&version=latest).

### 2.3. Trích xuất: giữ đúng dữ liệu qua ranh giới hệ thống

Extraction hướng tới việc đưa dữ liệu ra một consumer hoặc kho khác qua cơ chế được hỗ trợ. Ngoài ngữ nghĩa dữ liệu, hồ sơ cần chốt:

| Trường hợp đồng | Nội dung phải rõ |
|---|---|
| Nguồn | CDS kỹ thuật, hệ nguồn, client, edition/release và trạng thái phát hành phù hợp |
| Đường tích hợp | Loại kết nối/giao diện, consumer và tính năng cụ thể được sử dụng |
| Dữ liệu | Grain, khóa, trường amount/currency, bộ lọc và trường không được chuyển |
| Lượt nạp | Initial, full, initial-and-delta hoặc cơ chế khác đã xác minh, không chỉ chữ “delta” |
| Thay đổi | Thêm, cập nhật, xóa nếu có; ảnh sau hay sự kiện; quy tắc áp vào đích |
| Khôi phục | Ranh giới lượt hoàn thành, nhận lại, lỗi giữa chừng và điều kiện đối chiếu lại |
| Đích | Bảng hiện hành, lịch sử kỹ thuật, snapshot hay tập phục vụ báo cáo |
| Kiểm soát | Mốc nguồn, số khóa, subtotal, ngoại lệ và quyền tại đích |

Không phải thao tác “xuất Excel” nào cũng là extraction cho kho. Một tệp kết quả query có thể là bằng chứng đối chiếu hữu ích, nhưng không tự cung cấp khóa dòng, cơ chế thay đổi và khả năng nhận lại cần cho pipeline.

Trong SAP S/4HANA Cloud Public Edition, SAP mô tả tích hợp dựa trên các CDS được bật cho extraction, với các cơ chế và yêu cầu communication tương ứng. Điều này không cho phép lấy một CDS bất kỳ chỉ vì đã nhìn thấy trong ứng dụng. [SAP — Data Integration](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/c3a5da91691d4ebd89748d9f40af7a4c.html).

## 3. Không chọn CDS bằng tiền tố hoặc một annotation duy nhất

### 3.1. Dùng dấu hiệu đúng vai trò

SAP cung cấp supported capabilities và modeling pattern để mô tả các kịch bản tiêu thụ phù hợp. Một CDS có thể có nhiều supported capabilities, trong khi modeling pattern mô tả ý định chính. Các nhãn như `SQL_DATA_SOURCE`, `ANALYTICAL_QUERY`, `ANALYTICAL_PROVIDER` và `EXTRACTION_DATA_SOURCE` giúp sàng lọc; chúng không thay cho kiểm tra release, đường truy cập và kết quả nghiệp vụ. [SAP — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/6a6ff32b25dd473080e6aeddbefecfca.html?locale=en-US&state=PRODUCTION&version=2608.500).

| Dấu hiệu nhìn thấy | Được dùng để đặt câu hỏi nào? | Không được kết luận ngay |
|---|---|---|
| Tên bắt đầu bằng `I_`, `C_` hoặc tên custom | Đây có thể là lớp nào trong mô hình? | Mọi `C_` là query, mọi `I_` đều extract được |
| Supported capability liên quan SQL | Đường đọc này có nằm trong mục đích phù hợp không? | Được cấp quyền đọc từ bên ngoài hoặc đã có dịch vụ công bố |
| Modeling pattern phân tích | Đối tượng đóng vai trò gì trong mô hình phân tích? | Có thể dùng chính nó làm extractor chi tiết |
| Extraction enabled | Có cơ sở kiểm tiếp đường extraction không? | Delta/CDC, mọi kiểu connection và mọi consumer đều dùng được |
| Released | Được phát hành cho ngữ cảnh sử dụng nào? | Mọi cách truy cập, mở rộng và tích hợp đều được hỗ trợ |
| Data preview có số đúng | Bộ dữ liệu mẫu này qua phép đọc đã chọn cho ra gì? | Đã kiểm đủ tham số, thời điểm, quyền và vòng đời nạp |

Không sửa annotation của CDS SAP-delivered để ép một nguồn không phù hợp vào pipeline. Nếu thiếu khả năng, ghi gap, tìm đối tượng khác hoặc phương án mở rộng được cho phép theo môi trường.

### 3.2. Tách extraction enabled khỏi delta enabled

Trong metadata kỹ thuật, có thể gặp `@Analytics.dataExtraction.enabled: true`. Đây là dấu hiệu bật extraction cần kiểm cùng tài liệu của đối tượng; không phải cam kết rằng một dòng cấu hình đó tự tạo được CDC, một connection hay quyền tiêu thụ.

Trong hồ sơ, dùng ba dòng khác nhau:

- **Extraction:** đối tượng này được hỗ trợ làm nguồn cho đường tích hợp đã chọn không?
- **Change capture:** nguồn hỗ trợ cơ chế thay đổi nào trong release này?
- **Consumption:** connection, flow và đích có hỗ trợ đúng cơ chế đó không?

SAP cung cấp `I_DataExtractionEnabledView` để tra thông tin về CDS có thể extraction, trạng thái phát hành và thông tin CDC liên quan. Đây là nguồn trợ giúp khám phá, không phải kết quả kiểm thử kết nối của dự án. [SAP — CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html).

Một nguồn chỉ được xác minh initial/full vẫn có thể phù hợp với một yêu cầu nạp định kỳ nhỏ nếu kế hoạch vận hành chấp nhận. Nhưng không được ký “đạt” cho yêu cầu bắt thay đổi thường xuyên khi chưa có cơ chế phù hợp và bằng chứng tải đại diện.

### 3.3. Đừng nhầm capability của CDS với feature của connection

SAP Datasphere phân biệt remote table, replication flow, data flow và model import. Federation đọc nguồn không đồng nghĩa đã lưu một bản sao lịch sử. Khả năng thực tế còn phụ thuộc loại connection và cấu hình đã bật. [SAP — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US).

Đối với replication flow, cả source lẫn target phải hỗ trợ load type được chọn. Không biến một hàng tổng quát “S/4HANA hỗ trợ delta” thành kết luận rằng đối tượng cụ thể không khóa, có tham số hoặc khác cơ chế cũng sẽ chạy như mong muốn. Kiểm ma trận và hạn chế hiện hành trước khi thiết kế. [SAP — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html).

## 4. Lập phiếu phân loại cho đúng đối tượng, đúng consumer

Một phiếu không nên chỉ có ba checkbox “Read / Analytics / Extract”. Hãy ghi kết luận có điều kiện và bằng chứng thiếu.

```yaml
assessment_id: CDS-FIT-01
landscape: "Hệ và client kiểm thử đã được xác nhận"
product_context: "Edition, release và mức cập nhật lấy từ kiểm kê"
source_object: "Tên kỹ thuật đã xác minh, không dùng tên minh họa"
read_path:
  interface: "Giao diện thực tế được phép"
  grain: "Dòng đóng góp doanh thu"
  key: "Hợp đồng khóa đầy đủ của đối tượng"
  evidence: "Metadata, selection và tập khóa của lần chạy"
analytics_path:
  provider_and_query: "Danh tính hai đối tượng nếu là hai lớp"
  engine: "Đường thực thi đã xác nhận"
  measure: "Revenue = âm của signed FI amount trong mẫu này"
  currency: "VND; không cộng lẫn tiền tệ"
extraction_path:
  object: "Nguồn extraction đã xác minh, có thể khác read/query"
  connector_and_consumer: "Loại kết nối và đích cụ thể"
  load_contract: "Chưa chốt nếu chưa có bằng chứng cơ chế thay đổi"
  replay_rule: "Cùng bản dữ liệu không tạo thêm fact hiện hành"
release_and_access:
  usage_contract: "Ngữ cảnh phát hành và phạm vi tái sử dụng"
  source_identity: "Tài khoản tích hợp khác người đọc báo cáo"
  target_policy: "Quyền xem lại được kiểm tại đường tiêu thụ đích"
acceptance_state: "Chờ kiểm thử, không phải biên bản đã PASS"
```

Mẫu trên là cấu trúc hồ sơ, không phải cấu hình có thể deploy. Không đưa các giá trị mô tả vào hệ thống như một CDS hay connection thật.

Một capability được ghi “có” phải có nguồn bằng chứng cụ thể: tên tài liệu, phiên bản, metadata trong hệ thống hoặc kết quả ca thử. “Không rõ” không phải “không hỗ trợ”; nó là khoảng trống phải xử lý trước khi cam kết.

## 5. Luồng quyết định: bắt đầu từ đầu ra cần giữ đúng

```mermaid
flowchart TD
    A["Chốt sản phẩm dữ liệu và câu hỏi"] --> B["Ghi grain, khóa, thời điểm và quyền"]
    B --> C["Xác minh CDS trong đúng edition và release"]
    C --> D{"Đường tiêu thụ cần thiết?"}
    D --> E["Đọc dòng qua giao diện được phép"]
    D --> F["Phân tích qua provider và query phù hợp"]
    D --> G["Trích xuất qua nguồn và connection hỗ trợ"]
    E --> H["Đối chiếu trường, khóa và số dòng"]
    F --> I["Đối chiếu measure, chiều, biến và quyền"]
    G --> J["Thử initial, thay đổi và nhận lại"]
    H --> K["So bằng chứng ở cùng phạm vi"]
    I --> K
    J --> K
    K --> L{"Đủ bằng chứng và không còn gap chặn?"}
    L -->|"Có"| M["Chấp nhận đúng phạm vi đã kiểm"]
    L -->|"Chưa"| N["Ghi gap và chọn phương án khác"]
```

Ba nhánh có thể cùng được yêu cầu. Một nhánh đạt không xóa kết quả thất bại của nhánh khác. Nếu dự án chỉ cần danh sách đọc nội bộ, không ép thêm pipeline. Nếu cần kho lịch sử, không chốt bằng một query hiện hành.

## 6. Sản phẩm mẫu: ba đường đi của cùng một chỉ tiêu doanh thu

### 6.1. Bối cảnh và hợp đồng mẫu

Doanh nghiệp giả định cần ba đầu ra: kiểm tra dòng hạch toán doanh thu, báo cáo theo công ty và một tập fact ở kho để đối chiếu. Tất cả dữ liệu dưới đây là giả lập, không phải dữ liệu tenant hoặc tên CDS SAP thực.

Quy ước:

- Hệ nguồn `SYS-A`, client `100`, ledger `0L`, năm tài chính `2026`.
- Kỳ đối chiếu tháng 11/2026, theo Posting Date; toàn bộ dòng đã posted và thuộc nhóm tài khoản doanh thu đã xác nhận.
- Tiền tệ công ty là VND; bảng trình bày đơn vị **triệu VND**, không quy đổi tiền tệ.
- Một dòng là dòng tài khoản doanh thu. Đây không phải toàn bộ nhật ký cân bằng Nợ/Có.
- Khóa gồm nguồn, client, company, ledger, fiscal year, journal entry và item theo hợp đồng mẫu.
- `Revenue = -SignedFIAmount` cho đúng tập tài khoản mẫu. Không áp công thức này cho mọi account hoặc mọi API.
- Mốc nguồn R0 đã chốt; không có dòng đang chờ xử lý trong phạm vi R0.

### 6.2. Sáu dòng nguồn và kết quả độc lập

Các nhãn J1–J6 là bí danh ngắn. Trong phép đối chiếu phải dùng toàn bộ tuple khóa, không chỉ bí danh.

| Nhãn | Công ty | Entry / item | Diễn giải mẫu | Signed FI | Revenue |
|---|---|---|---|---:|---:|
| J1 | A100 | 900001 / 002 | Ghi doanh thu ban đầu | −100 | +100 |
| J2 | A100 | 900002 / 002 | Đảo J1 trong cùng kỳ | +100 | −100 |
| J3 | A100 | 900003 / 002 | Ghi thay thế đúng | −90 | +90 |
| J4 | A100 | 900004 / 002 | Credit memo đã posted | +10 | −10 |
| J5 | B200 | 900001 / 002 | Doanh thu công ty B | −80 | +80 |
| J6 | B200 | 900005 / 002 | Điều chỉnh giảm B | +5 | −5 |
| **Tổng** | | **6 khóa** | | **−155** | **+155** |

Tính độc lập:

```text
A100 = 100 − 100 + 90 − 10 = 80
B200 = 80 − 5 = 75
Toàn phạm vi = 80 + 75 = 155 triệu VND
Signed FI = −80 − 75 = −155 triệu VND
```

Số entry `900001/002` xuất hiện ở cả A100 và B200 là hai dòng hợp lệ khác nhau. Khử trùng chỉ bằng entry/item làm mất dữ liệu, không phải xử lý replay đúng.

### 6.3. Ba đối tượng ứng viên và quyết định mẫu

Để tránh bịa CDS thật, ký hiệu **OBJ-R**, **OBJ-Q**, **OBJ-E** dưới đây chỉ là nhãn trong hồ sơ giả định. Khả năng của chúng là dữ kiện bài tập do nhóm kiểm chứng cung cấp, không suy từ tên.

| Ứng viên | Bằng chứng giả định đã có | Vai trò được chọn | Phần không được suy thêm |
|---|---|---|---|
| OBJ-R | Được dùng qua đường đọc đã duyệt; trả sáu khóa và signed amount đúng R0 | Danh sách dòng để kiểm chứng | Chưa có bằng chứng extraction hoặc delta |
| OBJ-Q | Query phân tích trên provider đã định danh, trả A100=80/B200=75 | Báo cáo doanh thu | Hai hàng query không phải sáu fact nguồn |
| OBJ-E | Metadata extraction và connection được xác minh cho initial; initial R0 đạt sáu khóa/−155 | Nguồn đưa fact R0 vào kho | Chưa được tuyên bố delta cho đến khi kiểm riêng |

Đây là một quyết định có phạm vi: dùng ba đối tượng cho ba vai trò. Nếu metadata thực tế chứng minh OBJ-R đồng thời phù hợp extraction thì có thể giảm số đối tượng. Việc dùng chung phải có bằng chứng, không phải mục tiêu bắt buộc.

### 6.4. Hồ sơ đầu ra hoàn chỉnh

| Đầu ra | Grain và bằng chứng R0 | Giá trị phải đạt | Người xác nhận trong bài tập |
|---|---|---|---|
| READ-R0 | Sáu tuple khóa doanh thu, selection và danh tính đọc | Signed −155; A = −80 / B = −75 | Chủ dữ liệu nguồn cùng người kiểm thử |
| QUERY-R0 | Company × VND, query/provider và biến đã lưu | Hai hàng 80/75; total 155 | Chủ chỉ tiêu |
| FACT-R0 | Sáu dòng hiện hành, đủ khóa, initial hoàn thành | Signed −155; chuyển dấu đúng một lần khi tạo measure | Chủ tích hợp và chủ dữ liệu đích |
| REPORT-R0 | Model đích cùng selection và chính sách quyền | A = 80 / B = 75 / total 155 | Chủ chỉ tiêu và phụ trách phân quyền |
| EXCEPTION-R0 | Các dòng thiếu/trùng/mapping lỗi | Không có lỗi chưa giải thích trong phạm vi được chấp nhận | Người phụ trách vận hành |

Hai số −155 và +155 không mâu thuẫn nếu đúng hai phép đo đã khai báo. Ngược lại, không được đổi dấu tùy lúc để mọi báo cáo “trông giống nhau”. Phải lưu cột raw và quy tắc chuyển từ raw sang measure.

### 6.5. Ba phân tích thiết kế quan trọng

1. **Giữ bằng chứng chi tiết ngoài query tổng hợp.** Query hai hàng là đầu ra đúng của phân tích theo công ty, nhưng mất danh tính sáu dòng. Tập fact và hồ sơ đọc giữ bằng chứng drill/replay; không tạo khóa nhân tạo A/B rồi gọi đó là journal item.
2. **Xác minh source và target ở cùng mốc.** Initial FACT-R0 phải so với READ-R0, không với nguồn đã phát sinh thêm sau đó. Lịch chạy và thời gian hoàn thành là bằng chứng vận hành, không tự thay cho mốc dữ liệu đã thỏa thuận.
3. **Giữ cả dấu và phân bổ.** Total 155 chưa đủ: A100=100 và B200=55 vẫn có total 155 nhưng sai công ty. Sáu tuple và subtotal 80/75 là điều kiện nghiệm thu đồng thời.

### 6.6. Ngoại lệ có thể bị số tổng che khuất

**Mất cặp đảo:** nếu kho bỏ J1 và J2 vì thấy “hóa đơn đã hủy”, bốn dòng còn lại vẫn có Revenue 155. Tập fact không còn đầy đủ như hợp đồng sáu dòng. Kết luận FAIL cho fact mặc dù query tổng đúng; không tự xóa hai dòng nguồn khỏi danh sách expected để hợp thức hóa.

**Nguồn mới hơn kho:** sau R0, A100 có thêm J7, credit memo posted giảm 15, cùng Posting Date tháng 11. Khi được phép công bố R1, kỳ vọng là A = 65 / B = 75 / total 140 và bảy khóa. QUERY hiện hành 140 so với FACT-R0=155 chưa đủ để kết luận chọn sai extractor; trước tiên xác nhận kho đã được nạp tới R1 chưa. Giữ R0 và R1 riêng, không ghi đè biên bản cũ.

**Quyền khác nhau:** U-A chỉ được A100, U-B chỉ B200, U-AB cả hai, U-0 không được tập bảo vệ. Expected theo R0 lần lượt 80, 75, 155 và không tiết lộ chi tiết/tổng của tập bảo vệ. U-0 không thấy dữ liệu không có nghĩa doanh thu toàn tổ chức bằng 0.

### 6.7. Bộ ca nghiệm thu ba nhánh

| Ca | Đầu vào/thao tác | Kết quả kỳ vọng và bằng chứng |
|---|---|---|
| C-READ | Đọc R0 bằng đường đã duyệt | Sáu tuple, đúng trường tiền tệ/dấu; không có tuple thừa |
| C-ANALYZE | Chạy OBJ-Q với selection R0 | Hai subtotal 80/75 và total 155, cùng quy tắc measure |
| C-INITIAL | Nạp R0 qua OBJ-E | Lượt initial hoàn thành; sáu dòng hiện hành; signed −155 |
| C-REPEAT | Nhận lại nguyên sáu dòng R0 theo quy tắc pipeline đã duyệt | Fact hiện hành vẫn sáu khóa, không thành 12/310; log giao có thể tăng riêng |
| C-NETZERO | Bỏ J1/J2 khỏi một bản đích thử | Tổng vẫn 155 nhưng thiếu hai tuple: phải FAIL |
| C-ROLE | Dùng từng U-A/U-B/U-AB/U-0 ở báo cáo đích | Đúng phạm vi tương ứng, không lộ total 155 cho người không được cấp |
| C-LATE | So nguồn R1 với kho R0 | Nhận diện lệch mốc; chỉ đạt sau khi so đúng bản hoặc nạp/công bố R1 hợp lệ |

“PASS” chỉ được ghi khi ca đã thực sự chạy ở hệ kiểm thử và có chứng cứ. Bảng trên là expected của bài học, không tuyên bố hệ thống SAP thật đã được kiểm.

## 7. Một phép thử delta riêng để không nhầm ảnh sau với phát sinh

Dữ liệu doanh thu posted ở mục 6 được điều chỉnh bằng chứng từ mới, không bằng cách sửa tiền của dòng journal đã posted. Để minh họa **ảnh sau của một bản ghi được phép thay đổi**, dùng bộ dữ liệu giả lập độc lập `DELTA-ORD`: giá trị đơn hàng mở, không phải journal item và không cộng vào 155 ở trên.

| Mốc | Khóa nguồn đơn hàng | Giá trị hiện hành, triệu VND | Ý nghĩa |
|---|---|---:|---|
| D0 | O1 | 50 | Trạng thái ban đầu |
| D0 | O2 | 30 | Trạng thái ban đầu |
| D1 | O1 | 65 | Bản cập nhật thay thế 50; không phải phát sinh +65 |
| D1-replay | O1 | 65 | Nhận lại đúng bản D1, không có thay đổi nghiệp vụ mới |

Hợp đồng mock được giả định trả **after-image**, có khóa và nhận diện bản đủ để consumer áp đúng. Expected cho bảng hiện hành là:

- Sau D0: hai khóa, tổng 80.
- Sau D1: vẫn hai khóa, tổng 95; thay 50 bằng 65.
- Sau nhận lại cùng D1: vẫn hai khóa, tổng 95.
- Nếu append ảnh sau như fact mới: 50 + 30 + 65 = 145; replay tiếp thành 210. Đây là lỗi áp dữ liệu theo sai hợp đồng.

Nếu đích chủ ý lưu lịch sử giao nhận, nhiều hàng có thể hợp lệ ở **bảng log**. Nhưng view hiện hành phải chọn đúng trạng thái trước khi tính 95, và log không được mang tên measure “giá trị đơn hàng hiện tại”. Mốc kỹ thuật không tự biến thành lịch sử nghiệp vụ hoàn chỉnh.

Tài liệu ODP ABAP_CDS của SAP mô tả yêu cầu annotation, sự khác nhau full/delta và after-image trong cơ chế đó. Không áp mẫu này cho một connector khác nếu chưa kiểm tài liệu tương ứng. [SAP — Information About Data Transfer via ODP from ABAP CDS Views](https://help.sap.com/docs/SAP_NETWEAVER_750/ccc9cdbdc6cd4eceaf1e5485b1bf8f4b/af11a5cb6d2e4d4f90d344f58fa0fb1d.html).

Với initial-only, không có bằng chứng để kỳ vọng D1 tự đến. Với delta-only, không tự giả định O2 đã được khởi tạo. Mỗi lần nạp cần trạng thái khởi đầu được ghi rõ và đối chiếu đúng mô hình đích; không chọn load type chỉ vì tên nghe nhanh hơn.

## 8. Phạm vi phát hành, quyền và hiệu năng là các cổng riêng

### 8.1. Cùng CDS không đồng nghĩa cùng tập dữ liệu hiệu lực

Người chạy report và technical user tích hợp có thể có quyền khác nhau. Việc technical user được chuyển A+B không cho phép mọi người trên Datasphere hoặc SAC xem toàn bộ A+B. Phải xác định ai được đọc tại nguồn, ai được tích hợp, ai được xem lại tại đích và qua đường tiêu thụ nào.

Đối với CDS access control, tài liệu SAP nhấn mạnh điều kiện đánh giá phụ thuộc entity được truy cập và đường thực thi; không được giả định tất cả DCL của mọi lớp luôn tự cộng dồn. Có các hành vi riêng cho công cụ/key-user và analytical runtime. Dùng tài liệu đúng kiểu đối tượng và kiểm bằng danh tính đại diện. [SAP — CDS Access Controls](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361386606.html).

Không dùng kết quả admin làm expected quyền cho U-A. Tách hai phép so:

1. **Đúng số toàn bộ:** do người được cấp toàn bộ quyền kiểm bằng tập nguồn đầy đủ.
2. **Đúng quyền từng người:** so từng người với phần expected đã lọc theo chính sách được duyệt, bao gồm tổng, chi tiết và đường export/drill có liên quan.

### 8.2. Kết luận phát hành phải có địa chỉ sử dụng

Ghi rõ đối tượng được dùng làm nguồn cho custom development, analytical consumption hay integration nào. Một nhãn Released đơn lẻ chưa trả lời hết. Thông tin View Browser giúp khám phá trạng thái/capability; khả năng trong hệ đích vẫn phải được kiểm. [SAP — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html).

### 8.3. Không hứa realtime từ một lần đọc nhanh

Một data preview dưới một giây không phải SLA của query có nhiều chiều, cũng không phải SLA của pipeline. Hồ sơ tải phải ghi volume, bộ lọc, số người dùng, phạm vi company/period, mốc mới dữ liệu và cách đo. Chỉ nêu mục tiêu do dự án chấp nhận; không gán một ngưỡng chung cho mọi CDS SAP.

Nếu đường đọc đẩy truy vấn sang hệ nguồn mỗi lần gọi, ảnh hưởng nguồn khác với kho có bản sao. Nếu kho chậm nhận delta, số báo cáo có thể đúng với mốc đã công bố nhưng không đáp ứng nhu cầu mới dữ liệu. Ghi riêng tính đúng, tính đầy đủ và độ mới, không dùng “load thành công” để che một tiêu chí khác.

## 9. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong công việc | Cách sửa có thể kiểm chứng |
|---|---|---|
| Chọn theo tiền tố `I_`/`C_` | Giao nhầm query tổng hợp cho pipeline chi tiết | Lưu entity type, capability, grain và đường tiêu thụ bằng tên kỹ thuật thực |
| Data preview được coi là bằng chứng extraction | Chưa có cơ chế supported để chuyển đủ dữ liệu | Thử extraction qua đúng connection, lưu metadata và bản nhận ở đích |
| Extraction enabled được hiểu là CDC chắc chắn hoạt động | Dữ liệu mới không đến hoặc ca initial bị coi là đã có delta | Tách extraction, change capture và load type; kiểm cả source/target |
| Lấy hai hàng query làm sáu journal items | Mất khóa, không giải thích được đảo và replay | Giữ tập fact chi tiết riêng; query chỉ dùng đúng grain tổng hợp |
| Append after-image vào bảng hiện hành | DELTA-ORD thành 145 hoặc 210 thay vì 95 | Áp bản cập nhật theo khóa/hợp đồng; tách log khỏi current state |
| Bỏ cặp đảo vì tổng không đổi | Mẫu R0 chỉ còn bốn khóa nhưng total vẫn 155 | So tập khóa và số dòng bên cạnh signed/subtotal, không chỉ net |
| So nguồn hiện hành R1 với kho R0 | Đổ lỗi cho CDS khi thực tế khác mốc dữ liệu | Lưu mốc và trạng thái nạp; so đúng bản hoặc ghi chênh lệch có nguyên nhân |
| Giả định quyền source tự bảo vệ mọi báo cáo đích | U-A có thể thấy total 155 hoặc dòng B | Thử chính sách đích bằng người đại diện, cả tổng và chi tiết |
| Cộng nhiều tiền tệ hoặc đảo dấu hai lần | Số đúng ngẫu nhiên hoặc sai ý nghĩa | Giữ raw amount/currency, công thức measure và phép hiển thị thành các bước truy vết |
| Thêm annotation để vượt một gap chưa hiểu | Hợp đồng reuse/operation không được chứng minh | Ghi gap, chọn CDS/đường khác được hỗ trợ hoặc xin thiết kế mở rộng đúng phạm vi |

## 10. Bài thực hành

### Bài 1. Phân loại theo bằng chứng, không theo tên

Nhóm có ba hồ sơ giả lập. A cho phép đọc dòng chi tiết qua giao diện nội bộ được duyệt, chưa có tài liệu extraction. B là analytical query transient đã chạy đúng hai subtotal. C là nguồn extraction initial-only đã kiểm, chưa có delta. Yêu cầu gồm danh sách dòng, báo cáo phân tích và nạp thay đổi mỗi 30 phút theo mục tiêu dự án.

Lập bảng từng yêu cầu → ứng viên → bằng chứng đang có → gap → người cần xác nhận. Không gán bất kỳ tên CDS thật nào cho A/B/C. Nêu tại sao chưa được ký hoàn tất toàn bộ.

### Bài 2. Tổng 155 chưa chứng minh đủ dữ liệu

Expected R0 là sáu dòng mục 6, A = 80 / B = 75, total 155. Target T1 bỏ J1/J2. Target T2 giữ đủ sáu tuple nhưng trường company báo cáo của J4 bị map từ A sang B; khóa nguồn vẫn giữ nguyên, các amount không đổi. Target T3 đúng sáu dòng và mapping.

Tính số dòng và subtotal của mỗi target; lập kết luận đạt/không đạt cho fact hiện hành. Nêu tối thiểu hai bằng chứng phải lưu ngoài grand total.

### Bài 3. Nhận ảnh sau và chọn loại nạp

Bộ DELTA-ORD có O1=50/O2=30 tại D0. D1 cập nhật O1=65; consumer nhận D1 hai lần. Một bảng hiện hành đang có 50, 30, 65, 65. Kỹ sư muốn sửa bằng `DISTINCT amount` và cho rằng delta-only có thể tạo lại toàn bộ snapshot.

Tính hiện trạng sai và expected đúng; mô tả điều kiện cần có để xử lý bản D1; giải thích vì sao `DISTINCT amount` không phải cách sửa theo khóa và vì sao phải xác minh nền D0.

### Bài 4. Chấp nhận có điều kiện ba đường tiêu thụ

READ-R0 đúng sáu khóa/−155; QUERY hiện hành trả A = 65 / B = 75 / tổng 140 sau J7 giảm 15 của R1. Kho vẫn có R0, còn U-A trên báo cáo đích thấy A = 80 nhưng cũng thấy grand total 155. Delta chưa được kiểm; mục tiêu mới dữ liệu là 30 phút nhưng chưa đo.

Lập biên bản bốn dòng: tính đúng R0, độ mới R1, quyền U-A và delta/SLA. Mỗi dòng cần trạng thái, bằng chứng thiếu, hành động tiếp theo và người xác nhận. Không tự đổi CURRENT STATE của kho hoặc cấp thêm quyền để ép PASS.

## 11. Câu hỏi tự kiểm tra

1. Vì sao ba nhãn đọc/phân tích/trích xuất không nhất thiết loại trừ nhau?
2. Cube/provider và analytical query khác nhau ở điều gì khi kiểm một chỉ tiêu?
3. Có annotation extraction enabled nhưng chỉ initial được kiểm thì có thể cam kết delta không? Vì sao?
4. Query hai hàng có thể so với extractor sáu hàng bằng cách nào mà không ép chúng có cùng grain?
5. Người U-0 không nhận được dòng nào có chứng minh doanh thu toàn tổ chức bằng 0 không?

## 12. Đáp án gợi ý

<details>
<summary>Đáp án bốn bài thực hành</summary>

**Bài 1.** Bảng tối thiểu:

| Yêu cầu | Ứng viên | Bằng chứng | Gap/điều kiện còn mở | Người xác nhận |
|---|---|---|---|---|
| Đọc dòng | A | Đường đọc nội bộ được duyệt | Kiểm grain/khóa/currency/quyền theo danh tính | Chủ nguồn và developer phụ trách giao diện |
| Phân tích | B | Query transient trả subtotal đúng | Giữ query/provider/biến và thử người dùng ngoài admin | Chủ chỉ tiêu cùng phụ trách phân quyền |
| Initial kho | C | Initial-only đã kiểm | So tập khóa, mốc và subtotal ở đích | Chủ tích hợp/đích |
| Thay đổi 30 phút | Chưa có phương án đã chứng minh | Không có bằng chứng delta/SLA | Xác minh nguồn/connection/target và đo ca thay đổi/tải đại diện | Chủ tích hợp và chủ yêu cầu độ mới |

Chưa thể ký toàn bộ vì initial không thay cho delta và một lần query đúng không chứng minh đầy đủ quyền hoặc thời gian cập nhật.

**Bài 2.** T1 có bốn dòng; A=90−10=80, B=80−5=75, total 155. Nó FAIL vì thiếu hai tuple J1/J2. T2 có sáu dòng: A=100−100+90=90; B=80−5−10=65; total 155. Nó FAIL vì mapping company sai dù grand total vẫn đúng. T3 có sáu dòng, A = 80 / B = 75 / tổng 155, đạt kiểm số liệu R0 khi các điều kiện phạm vi khác cũng đúng. Lưu tập khóa thiếu/thừa và bảng subtotal theo company; thêm mapping lineage để truy J4 từ nguồn đến chiều báo cáo.

**Bài 3.** Bảng đối chiếu current state phải phân biệt số lần giao với số khóa còn hiệu lực:

| Mốc kiểm | Bản ghi hiện hành đúng | Số khóa / tổng đúng, triệu VND | Kết luận với lỗi được nêu |
|---|---|---|---|
| Sau D0 đã đối chiếu đủ | O1=50; O2=30 | 2 / 80 | Đây là nền đầu vào cần chứng minh, không suy từ tên load type |
| Sau khi áp D1 lần đầu | O1=65; O2=30 | 2 / 95 | Thay bản 50 của O1, không thêm một đơn mới |
| Sau khi nhận lại đúng D1 | O1=65; O2=30 | 2 / 95 | Cùng ảnh sau đã áp không đổi current state; log giao nhận có thể có thêm hàng riêng |
| Bảng sai trong đề | 50; 30; 65; 65 được cộng chung | Không phải current state hợp lệ; 4 hàng / 210 | Giữ hai bản cũ/mới và bản nhận lại gây sai tổng; phải xử lý theo khóa và hợp đồng phiên bản |

Consumer phải biết khóa đầy đủ, kiểu ảnh sau, nhận diện phiên bản/thứ tự và quy tắc áp đúng D1; không coi 65 là phát sinh. `DISTINCT amount` tạo 50/30/65 = 145, vẫn giữ bản cũ 50; nếu hai đơn hợp lệ cùng 65 thì còn làm mất một đơn. Delta-only không tự mang lại O2 nếu nó không thay đổi sau lúc bắt đầu. Phải khôi phục hoặc chứng minh baseline và đối chiếu full current state trước khi công bố snapshot. Không tự chọn “hàng đến cuối cùng” nếu hợp đồng không chứng minh thứ tự hay phiên bản đó là mới nhất.

**Bài 4.** Biên bản có thể ghi:

| Hạng mục | Trạng thái | Bằng chứng/hành động cần có | Người xác nhận |
|---|---|---|---|
| Số liệu R0 | Đạt phần đã so | Giữ sáu khóa, signed −155 và subtotal 80/75 của R0 | Chủ chỉ tiêu/chủ đích |
| Nguồn R1 so kho R0 | Chưa đạt nhu cầu cập nhật nếu R1 phải có | Xác minh J7, mốc nạp; sau nạp hợp lệ so bảy khóa và các số 65/75/140; không sửa biên bản R0 | Chủ tích hợp và vận hành |
| U-A thấy total 155 | FAIL quyền | Chặn lộ total ngoài phạm vi; thử lại subtotal, chi tiết và đường liên quan bằng U-A | Phụ trách phân quyền/chủ dữ liệu |
| Delta và 30 phút | Chưa chứng minh | Kiểm khả năng đường nạp, nhận lại, trạng thái lỗi; đo độ mới theo tải/mốc đã thỏa thuận | Chủ tích hợp/chủ yêu cầu |

Một phần đạt không biến toàn bộ báo cáo thành đạt. Giữ trạng thái release/công bố theo quy trình dự án và không bỏ qua lỗi quyền vì số A = 80 đúng.

</details>

<details>
<summary>Đáp án năm câu tự kiểm tra</summary>

1. Một entity có thể phù hợp nhiều cách tiêu thụ nếu có bằng chứng cho từng đường. Các nhãn biểu thị hợp đồng cần kiểm, không phải ba loại đối tượng chắc chắn tách rời.
2. Provider cung cấp mô hình dữ liệu phân tích; query xác định tiêu thụ qua runtime, biến/chiều/phép tính liên quan. Kiểm đúng provider chưa thay cho kiểm đúng query và selection đã chạy.
3. Không. Extraction, capture và load type là các điều kiện riêng; initial chỉ cho bằng chứng của lần lấy dữ liệu ban đầu, chưa chứng minh thay đổi hoặc khôi phục.
4. Tổng hợp tập extractor theo cùng scope, dấu, company và currency để so 80/75/155; đồng thời kiểm riêng sáu khóa của fact. Không coi hai hàng query là hai journal items hoặc yêu cầu extractor phải trả hai hàng.
5. Không. Không có dữ liệu có thể do quyền hoặc điều kiện khác. Expected của U-0 là không tiết lộ tập bảo vệ theo thiết kế, không phải một kết luận tài chính cho toàn doanh nghiệp.

</details>

## 13. Checklist nghiệm thu phân loại CDS

- [ ] Đã ghi sản phẩm cần bàn giao: đọc dòng, phân tích, trích xuất hoặc tổ hợp rõ ràng.
- [ ] Đã xác minh edition/release, hệ/client và danh tính kỹ thuật của từng đối tượng.
- [ ] Đã ghi loại entity, grain và khóa đầy đủ, không suy từ tiền tố tên.
- [ ] Đã lưu capability/modeling pattern và trạng thái phát hành phù hợp đường dùng.
- [ ] Đã tách provider/query và kiểm ngữ cảnh phân tích thực tế.
- [ ] Đã truy amount/currency/dấu từ nguồn qua measure đến cách hiển thị.
- [ ] Đã kiểm nguồn extraction cùng connection, consumer và load type cụ thể.
- [ ] Đã đối chiếu tập khóa, số dòng, subtotal và grand total tại cùng mốc dữ liệu.
- [ ] Đã thử nhận lại/thay đổi theo hợp đồng, không cộng log giao thành current fact.
- [ ] Đã thử người được phép/không được phép tại đường tiêu thụ đích.
- [ ] Đã ghi riêng gap về delta, độ mới, tải, lịch sử và khôi phục; không đổi “chưa rõ” thành PASS.
- [ ] Đã lưu biên bản đúng phạm vi được kiểm và giữ bản trước khi dữ liệu hoặc mô hình thay đổi.

Kết luận: chọn đúng CDS là chọn đúng **đối tượng + đường tiêu thụ + ngữ cảnh sử dụng + bằng chứng dữ liệu**. Số đẹp trên một màn hình là điểm bắt đầu đối chiếu, không phải giấy phép dùng CDS đó cho mọi mục đích.

## Tài liệu tham khảo

Các trang dưới đây là nguồn SAP chính thức đã được kiểm tra để xác định phạm vi khái niệm. Khi triển khai, chọn đúng edition/release và tài liệu của connector thực tế; các case và tên ứng viên trong bài là giả lập, không phải chứng nhận một tenant đã có khả năng đó.

1. [SAP S/4HANA Cloud — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/6a6ff32b25dd473080e6aeddbefecfca.html?locale=en-US&state=PRODUCTION&version=2608.500): tra supported capabilities, modeling pattern và ý định tiêu thụ của CDS.
2. [SAP ABAP Cloud — Entity Modeling](https://help.sap.com/docs/abap-cloud/abap-data-models/entity-modeling) và [CDS Analytical Projection View](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-analytical-projection-view?locale=en-US&state=PRODUCTION&version=latest): phân biệt persistent/transient entity và đường thực thi analytical query hiện đại.
3. [SAP S/4HANA Cloud Public Edition — Data Integration](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/c3a5da91691d4ebd89748d9f40af7a4c.html) và [CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html): tra extraction-supported context và nguồn khám phá khả năng extraction/CDC; trang catalog phải được chọn đúng phiên bản hệ nguồn.
4. [SAP Datasphere — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US) và [Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): kiểm phương thức tích hợp và load type theo cả source lẫn target.
5. [SAP — Information About Data Transfer via ODP from ABAP CDS Views](https://help.sap.com/docs/SAP_NETWEAVER_750/ccc9cdbdc6cd4eceaf1e5485b1bf8f4b/af11a5cb6d2e4d4f90d344f58fa0fb1d.html): phạm vi ODP ABAP_CDS, annotation, full/delta và after-image; không dùng thay tài liệu một đường tích hợp khác.
6. [SAP — CDS Access Controls](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361386606.html): tra entity/đường truy cập được đánh giá quyền và các lưu ý của analytical queries; kiểm lại bằng người dùng đại diện.
7. [SAP S/4HANA Cloud — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): khám phá CDS, capability, trạng thái phát hành và danh sách extraction-enabled trong phạm vi ứng dụng.
