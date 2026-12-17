# Chọn nạp đầy đủ, delta hoặc CDC theo khả năng nguồn

> **Trọng tâm bài học:** chọn cách nạp dữ liệu SAP từ khả năng được hỗ trợ của nguồn và công cụ đích, rồi chứng minh báo cáo giữ đúng trạng thái chứng từ qua lần nạp đầu, thay đổi và chạy lại. **Nguyên tắc cốt lõi:** full, delta và CDC không phải ba nút có thể thay nhau tùy ý; cần tách phạm vi được đọc, cách phát hiện thay đổi và cách áp dụng thay đổi ở đích. Nạp ít hơn chỉ có giá trị khi không bỏ lịch sử cần thiết, dòng âm, xóa hợp lệ hoặc thay đổi của bản ghi cũ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt full, delta, CDC và ba lựa chọn load type thường gặp của replication flow.
2. Lập hồ sơ nguồn–giao diện–consumer–chế độ tải có bằng chứng đúng edition và release.
3. Chọn cơ chế nạp cho bảng hiện trạng hoặc nhật ký sự kiện theo yêu cầu độ mới, lịch sử và phục hồi.
4. Tính kết quả initial, update, insert, delete và replay bằng tập khóa, số có dấu và tổng theo công ty.
5. Đặt cổng nghiệm thu và phương án thay thế khi nguồn chỉ có full, thiếu khả năng xóa hoặc mất tính liên tục delta.

## 1. Ba quyết định thường bị gộp vào một chữ “delta”

Một nhóm dự án muốn lấy dữ liệu từ SAP sang Datasphere, biến đổi trong lớp mô hình và đưa chỉ tiêu lên SAP Analytics Cloud. Người phụ trách báo cáo yêu cầu “cập nhật 15 phút một lần”. Nhóm tích hợp trả lời “dùng CDC là xong”. Câu trả lời này chưa xác định:

- Đối tượng nguồn có được hỗ trợ trên tuyến đang dùng hay không.
- Đích cần toàn bộ hiện trạng, các giao dịch phát sinh mới hay lịch sử từng lần thay đổi.
- Bản ghi cũ bị sửa, bị xóa hoặc đổi điều kiện lọc sẽ được phản ánh thế nào.
- Các thay đổi trong lúc chạy initial được nối với lần nhận delta đầu tiên ra sao.
- Cách biết lần chạy lại không làm tiền tăng gấp đôi.
- Bao lâu sau khi nguồn thay đổi thì người xem thực sự thấy số mới đã được kiểm chứng.

Vì vậy, trước hết phải tách ba lớp quyết định.

| Lớp | Câu hỏi phải trả lời | Một số lựa chọn | Bằng chứng cần giữ |
| --- | --- | --- | --- |
| Phạm vi thu nhận | Đọc lại toàn bộ phạm vi hay chỉ phần thay đổi? | Full, initial rồi delta, delta-only cho phạm vi phù hợp | Bộ lọc, mốc bắt đầu, tập dữ liệu được cam kết |
| Cơ chế phát hiện | Nguồn nhận biết thay đổi bằng gì? | CDC được hỗ trợ, delta của extractor, timestamp đáng tin, full snapshot để so sánh theo thiết kế | Tài liệu nguồn, metadata và phép thử thay đổi |
| Cách áp dụng ở đích | Một bản ghi nhận được có nghĩa gì? | Ảnh hiện trạng để cập nhật theo khóa, lượng thay đổi để cộng có kiểm soát, sự kiện để lưu log | Khóa, operation/record mode, thứ tự và hợp đồng đích |

**Delta là phần thay đổi; CDC là một cách thu nhận thay đổi.** Một tuyến có thể dùng CDC để cung cấp delta sau initial. Một extractor khác có delta nhưng không được mô tả là cơ chế CDC của ABAP CDS. Một file full định kỳ cũng có thể được dự án so sánh với snapshot trước để tìm khác biệt, nhưng đó không làm file trở thành một nguồn CDC có sẵn.

### 1.1. Full không đồng nghĩa append và delta không đồng nghĩa cộng tiền

Full nghĩa là lấy toàn bộ dữ liệu **thuộc phạm vi lựa chọn đã chốt**, không nhất thiết toàn bộ cơ sở dữ liệu SAP. Nếu phạm vi là công ty 1000, năm 2027 và loại đối tượng đã chọn, một lần full phải đủ phạm vi đó. Nó không có nghĩa đã lấy dữ liệu của công ty 2000.

Sau khi đọc full, đích có thể được thay thế một snapshot hoặc được cập nhật theo khóa, tùy công cụ và cấu hình. Hai cách này xử lý bản ghi biến mất khỏi nguồn khác nhau. Không được nhìn chữ full rồi mặc định rằng dòng cũ ở đích sẽ tự mất.

Tương tự, một delta có thể mang:

- Ảnh sau thay đổi của một khóa: số mới là 95, không phải cộng thêm 95.
- Phần chênh lệch đã có ngữ nghĩa cộng: tăng 15.
- Một chỉ báo xóa và khóa, không có số tiền để cộng.
- Một thay đổi thuộc tính không làm đổi tiền nhưng làm đổi nhóm báo cáo.

Tài liệu BW phân biệt delta kiểu ghi đè ảnh sau với delta cộng dồn; vì vậy phải xác nhận delta process của DataSource và mô hình đích tương ứng, không áp một công thức cho mọi extractor. [Using Generic BW Deltas](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/cc3c3473cd93460b9ed506e7f25cd3a7.html).

### 1.2. Phân biệt ba loại sản phẩm dữ liệu

| Sản phẩm cần tạo | Điều người đọc mong đợi | Sai lầm điển hình |
| --- | --- | --- |
| Bảng hiện trạng | Mỗi khóa có trạng thái hiện hành trong phạm vi đã nạp | Append mọi after-image khiến một giao dịch xuất hiện nhiều lần |
| Snapshot công bố | Có thể tái hiện bộ số tại một phiên chốt cụ thể | Chỉ giữ bảng hiện tại rồi gọi lại số cũ bằng nhãn ngày |
| Nhật ký thay đổi | Giữ các sự kiện đã quan sát và ngữ nghĩa của chúng | Cộng tất cả payload amount rồi coi là tổng hiện trạng |

Một bảng hiện trạng có thể phục vụ báo cáo mới nhất, nhưng không tự lưu mọi giá trị từng có của một bản ghi. Một log CDC có thể chứa nhiều lần đổi của cùng khóa, nhưng muốn biết trạng thái cuối vẫn cần xử lý theo hợp đồng. Bản thân việc chọn CDC không quyết định chính sách lịch sử của báo cáo.

## 2. Kiểm chứng khả năng nguồn trước khi chọn chế độ tải

Đơn vị xét duyệt phải là **một tổ hợp cụ thể**, không phải tên thương hiệu hoặc tên connector:

```text
Source system / edition / release / component level
+ source object / grain / key / release status
+ interface and connection feature
+ consumer / target type / space type
+ supported load type
+ update and delete semantics
+ runtime identity and permissions
```

Một hệ thống on-premise không có nghĩa mọi bảng hoặc CDS đều đọc được bằng mọi giao diện. Hai CDS cùng chạy được preview có thể khác khả năng extraction và delta. Một connection dùng cho federation không tự chứng minh cùng đối tượng dùng được cho replication flow.

### 2.1. Những bằng chứng không được thay thế cho nhau

| Bằng chứng đang có | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Connection validation thành công | Một số prerequisite kết nối được đáp ứng theo phép validation đó | Mọi object, chế độ và phạm vi quyền đều dùng được |
| Preview trả dữ liệu | Đã đọc được tập preview qua đường thử | Đã đọc đủ phạm vi hoặc có delta/xóa/phục hồi |
| CDS có extraction enabled | Có chỉ dấu về khả năng extraction cần kiểm tiếp theo tuyến | Chắc chắn có CDC, được consumer phát hiện hoặc hỗ trợ mọi mode |
| Object có trường ngày | Có một thuộc tính thời gian | Trường cập nhật mọi lần đổi, có thứ tự đủ chính xác hoặc phát hiện xóa |
| Tùy chọn Initial and Delta xuất hiện | Cấu hình cho tổ hợp đang xét có lựa chọn này | Bộ dữ liệu đã đúng, không có khoảng trống initial/delta hoặc đạt SLA |
| Tổng initial khớp | Có một bằng chứng về giá trị tại phiên thử | Đúng tập khóa, quyền và mọi lần cập nhật sau đó |

Với replication flow, SAP yêu cầu cả connection nguồn lẫn đích hỗ trợ load type được chọn. Bảng khả năng ở cấp connection là cổng đầu, sau đó vẫn phải kiểm yêu cầu của source object. [Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html).

### 2.2. Trường hợp ABAP CDS cần kiểm điều gì?

Đối với tuyến CDS extraction được tài liệu Datasphere mô tả, cần kiểm các CDS đã phát hành phù hợp, có khả năng extraction và tồn tại trong hệ thống đang kết nối. C1/extraction, khả năng CDC và mức hỗ trợ của consumer là các cổng khác nhau. Không dùng tên gần giống để thay object chưa có trong release nguồn. [SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a49a1e3cc50f4af89711d8306bdd8f26.html).

Với cơ chế CDC của ABAP CDS được mô tả trong Analytics Annotations, hệ thống ghi nhận thay đổi các bảng liên quan; trường hợp projection đơn giản có thể suy ra mapping, còn mô hình phức tạp cần mapping phù hợp. Đó không phải quyền thêm annotation tùy ý để biến một view bất kỳ thành nguồn delta đã được chứng nhận. [Analytics Annotations](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/c2dd92fb83784c4a87e16e66abeeacbd.html?locale=en-US&state=PRODUCTION&version=202110.002).

Một hồ sơ lựa chọn nên trả lời được:

1. Object được phép sử dụng trên đường nào và cho mục đích nào?
2. Initial có được hỗ trợ không? Delta dùng cơ chế gì?
3. Insert, update, delete của dữ liệu chính có đi tới đích không?
4. Thay đổi bảng được join hoặc text có làm thay đổi kết quả cần tải không?
5. Khóa ở view có đủ để định danh một dòng và áp thay đổi không?
6. Filter hoặc tham số có giới hạn nào trên tuyến đã chọn?
7. Thay đổi định nghĩa view có yêu cầu thao tác vòng đời hoặc nạp lại theo tài liệu không?
8. Ai đã xác minh bằng chứng và còn điều gì chưa thử?

Danh mục CDS có khả năng extraction của SAP giúp khảo sát nguồn hỗ trợ full và CDC. Nó không thay thế kiểm tra release thực tế và phép thử từ consumer dự kiến. [CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html).

### 2.3. Không mang điều kiện của một tuyến sang tuyến khác

ABAP SQL service exposure là một tuyến riêng. Với tuyến đó, đối tượng, cấu hình phơi bày và điều kiện delta phải theo tài liệu SQL service tương ứng. Không sao chép toàn bộ giả định của ODP hoặc CDS extraction sang SQL service chỉ vì cùng nguồn là CDS view entity. [Creating a Replication Flow for SQL Service Exposure](https://help.sap.com/docs/abap-cloud/abap-integration-connectivity/creating-replication-flow-for-sql-service-exposure).

Tương tự, thuật ngữ record mode trong BW có ngữ nghĩa riêng. Khi đọc từ nguồn BW hoặc qua adapter có chuyển đổi record mode, cần biết dữ liệu đích nhận là ảnh trước, ảnh sau, ảnh cộng hay chỉ báo xóa. Không quy định một cột giả lập `op='D'` là payload chuẩn của mọi sản phẩm. [Extractor RecordMode](https://help.sap.com/docs/SUPPORT_CONTENT/eim/3361405908.html).

## 3. Chuyển yêu cầu báo cáo thành quyết định nạp

### 3.1. Chốt yêu cầu trước khi so tốc độ

Không bắt đầu bằng câu hỏi “nguồn này có CDC không?”. Bắt đầu bằng câu hỏi “đích phải biểu diễn điều gì và được phép cũ bao lâu?”. Hồ sơ cần ít nhất các mục sau:

| Thành phần | Ví dụ cách chốt | Lý do ảnh hưởng lựa chọn |
| --- | --- | --- |
| Phạm vi | Hai công ty, một hệ nguồn, các khóa năm 2027 thuộc object đã chọn | Full/delta đều phải giữ cùng phạm vi |
| Sản phẩm đích | Bảng hiện trạng; một dòng cho mỗi khóa đủ | Cần cập nhật/xóa, không append after-image |
| Lịch sử ban đầu | Phải có mọi dòng đang tồn tại trong phạm vi | Không chọn Delta Only trên đích rỗng để thay initial |
| Độ mới | Thay đổi đã commit phải có trong phiên báo cáo được chấp nhận trong 15 phút ở điều kiện đã thử | Tần suất poll không phải toàn bộ thời gian đáp ứng |
| Loại thay đổi | Insert, update, delete kỹ thuật, đổi thuộc tính và bản ghi âm | Chỉ bắt insert không đủ |
| Khối lượng | Số dòng hiện có, số thay đổi trong cao điểm và kích thước bản ghi | Đánh giá chi phí full và khả năng đuổi kịp |
| Độ nhất quán | Cùng mốc nguồn hoặc cơ chế nối initial/delta được hỗ trợ | Tránh gap, chồng lặp và bộ số trộn phiên |
| Gián đoạn | Khoảng ngừng được phép và bằng chứng checkpoint còn dùng được | Không mất log rồi tiếp tục giả như không có sự cố |
| Công bố | Giữ phiên trước khi candidate chưa qua cổng chất lượng | Tránh thay bộ số đúng bằng bộ số mới chưa đầy đủ |
| Quyền | Tài khoản nhận dữ liệu và người dùng báo cáo có phạm vi xác định | CDC không tự làm quyền ở nguồn truyền xuống người xem |

Các giá trị cụ thể trong bảng hợp đồng là quyết định của dự án, không phải mặc định SAP. Khi dùng cho một dự án thật, cần ghi ai chấp nhận độ mới, độ đầy đủ và thời gian khôi phục.

### 3.2. Ma trận lựa chọn thực dụng

| Điều kiện đã xác minh | Phương án có cơ sở xem xét | Điều kiện phải kiểm trước khi chốt |
| --- | --- | --- |
| Nguồn nhỏ, đổi ít; báo cáo chấp nhận một bản/ngày | Full snapshot định kỳ | Phạm vi đủ, cách công bố và xử lý dòng biến mất; thời lượng và tải nguồn |
| Cần toàn bộ hiện trạng và cập nhật thường xuyên; nguồn/đích hỗ trợ | Initial rồi delta, có thể dùng CDC của tuyến | Nối initial–delta, update/delete, replay, retention và độ trễ đầu-cuối |
| Nguồn có delta extractor ổn định nhưng không phải CDC CDS | Dùng delta của extractor theo hợp đồng | Delta process, ngữ nghĩa ảnh và khả năng tiêu thụ của đích |
| Có timestamp sửa đổi đáng tin nhưng không có feed xóa | Incremental theo timestamp cho phần được chứng minh, kèm chiến lược xử lý xóa riêng | Timestamp bao phủ mọi lần đổi; biên/safety window; đầy đủ lịch sử; không hứa phát hiện xóa từ timestamp đơn thuần |
| Chỉ cần các sự kiện mới từ mốc đã duyệt; không cần snapshot đầy đủ | Delta Only nếu tuyến hỗ trợ và nghiệp vụ chấp nhận giới hạn | Mốc capture, đối tượng log/hiện trạng, sự kiện cập nhật khóa chưa có và khả năng mất lịch sử |
| Không có cách nạp đáp ứng đủ yêu cầu trên tuyến được hỗ trợ | HOLD, đổi yêu cầu hoặc đánh giá tuyến khác được hỗ trợ | Không chọn cơ chế kém hơn rồi giữ nguyên lời hứa SLA/đầy đủ |

**Full có thể là lựa chọn tốt**, không phải phương án mặc định “kém hiện đại”. Nó dễ giải thích cho một danh mục ít thay đổi và một phiên chốt rõ ràng. Ngược lại, nạp full lớn liên tục có thể tạo áp lực nguồn mà không đạt độ mới. Quyết định phải dựa vào dữ kiện của phạm vi, không dựa vào sở thích công nghệ.

**Delta không luôn rẻ hơn trong mọi điều kiện.** Phải vận hành capture, checkpoint, giám sát và khôi phục; một nguồn thay đổi gần toàn bộ phạm vi có thể không đem lại mức giảm tải như dự kiến. So sánh trên tải đại diện và bằng chứng quan sát được, không chỉ số dòng initial.

### 3.3. Load type trên Datasphere không phải công tắc tạo năng lực nguồn

Trong replication flow, Initial Only nạp một lần; Initial and Delta tiếp tục nhận thay đổi sau initial; Delta Only bỏ qua tập sẵn có và nhận thay đổi tiếp theo trên tuyến hỗ trợ. Không phải nguồn/đích nào cũng có cả ba lựa chọn. Tên này mô tả hành vi của flow, không thay việc xác minh source object.

Delta Only có thể để thiếu các khóa cũ không thay đổi; không dùng một initial tách rời với delta-only mới như bằng chứng mặc nhiên về tính liên tục. Muốn ghép phải chứng minh được điểm nối theo quy trình được hỗ trợ. [Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html).

```mermaid
flowchart TD
    A["Chốt phạm vi, sản phẩm đích và độ mới"] --> B{"Cần hiện trạng đầy đủ cả dữ liệu cũ?"}
    B -->|Có| C{"Tuyến hỗ trợ initial và cập nhật cần thiết?"}
    B -->|Không| D{"Đã duyệt chỉ nhận từ mốc mới?"}
    D -->|Có| E{"Tuyến hỗ trợ Delta Only và semantics rõ?"}
    E -->|Có| F["Thử Delta Only với giới hạn lịch sử được ghi rõ"]
    E -->|Không| G["Đánh giá tuyến hoặc yêu cầu khác"]
    D -->|Chưa| G
    C -->|Có| H["Thử initial + delta theo cơ chế nguồn"]
    C -->|Không| I{"Full đủ phạm vi và đạt yêu cầu độ mới/tải?"}
    I -->|Có| J["Thử full snapshot có công bố kiểm soát"]
    I -->|Không| G
    H --> K["Kiểm khóa, ảnh thay đổi, xóa, replay, quyền và phục hồi"]
    J --> K
    F --> K
    K --> L{"Đủ bằng chứng trong phạm vi đã cam kết?"}
    L -->|Có| M["Chấp nhận có phạm vi, monitor và điều kiện xem xét lại"]
    L -->|Không| N["HOLD hoặc FAIL; giữ phiên công bố hợp lệ"]
```

Sơ đồ là quy trình ra quyết định học tập. Nó không gọi API và không hướng dẫn khởi tạo lại subscriber, sửa quyền hoặc thay đổi dữ liệu SAP thật.

## 4. Ví dụ hoàn chỉnh: cùng dữ liệu nguồn, bốn cách nạp cho kết quả khác nhau

### 4.1. Yêu cầu và giả định của tình huống

Nhóm phân tích xây dựng bảng hiện trạng `DOC_STATE` cho một **đối tượng tài liệu vận hành giả lập** trong SAP, sau đó mô hình hóa để dùng trong báo cáo. Amount có dấu được giữ cùng `DocumentCurrency`. Đối tượng này cho phép sửa amount và xóa một bản ghi vận hành theo hợp đồng của bài; đây **không phải** hướng dẫn sửa/xóa bút toán SAP đã hạch toán. Một bút toán đảo hợp lệ phải giữ theo ngữ nghĩa nguồn, không tự chuyển thành xóa bản ghi cũ.

Hợp đồng `LOAD-CHOICE-V1` quy định:

```text
Source fixture: DOC-S0 / DOC-S1
Source identity: EDU1, client 100
Scope: CompanyCode in {1000, 2000}; FiscalYear = 2027
Target product: current state, one row per full business key
History at initialization: all rows existing in scope are required
Amount: signed operational amount; currency = EUR for every fixture row
Required changes: insert, update amount, update group, physical delete
Reporting requirement: latest accepted state, not an event-log sum
Initialization window: <= 4 hours before first accepted publication
Freshness objective after initial catch-up: <= 15 minutes end-to-end
Publication: candidate first, expose only after completeness checks
```

Khóa đủ là:

```text
(SourceSystem, Client, CompanyCode, FiscalYear, DocumentID, ItemID)
```

Các nhãn R01–R10 là định danh dễ đọc của fixture. Chúng không thay khóa nghiệp vụ khi thiết kế bảng. Mọi dòng trong fixture thuộc cùng nguồn `EDU1`, client `100` và năm `2027`.

Về khả năng sản phẩm, nhóm có ba ứng viên **giả lập đã có hồ sơ kiểm thử riêng trong tình huống**:

- **A:** object chỉ được tuyến đang xét hỗ trợ full. Một thử tải đại diện giả lập mất 80 phút cho 200.000 dòng; độ mới một ngày có thể chấp nhận, nhưng yêu cầu hiện tại là 15 phút.
- **B:** nguồn có delta theo timestamp, nhưng hồ sơ chỉ chứng minh insert/update và không có feed xóa. Chưa có chiến lược được duyệt để phát hiện dòng bị xóa.
- **C:** tuyến nguồn–consumer hỗ trợ initial và delta bằng CDC phù hợp; hồ sơ kiểm thử giả lập đã bao gồm insert/update/delete, khóa, điểm nối và replay. Initial cùng phạm vi mất 80 phút; sau catch-up, thử delta cao điểm đáp ứng công bố trong tối đa 7 phút ở điều kiện đã thử.

Các thời lượng, khối lượng và kết quả vừa nêu là **dữ kiện học tập**, không phải benchmark SAP, tên object được phát hành hoặc tuyên bố đã chạy runtime. Khi áp dụng thật phải thay bằng evidence của hệ thống, release, connection và object cụ thể.

### 4.2. Snapshot S0 trước thay đổi

`S0` là tập được chốt tại mốc nguồn Q0 trong bộ thử. Thời điểm nhãn là `2027-02-01T00:00:00Z`. Việc ánh xạ Q0 tới cơ chế snapshot/checkpoint thật phải theo tuyến được hỗ trợ; không dùng timestamp nhãn để tự đoán token delta.

| Nhãn | Công ty | DocumentID | ItemID | PostingDate | Amount EUR | Nhóm S0 |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | 1000 | 900001 | 001 | 2027-01-20 | 100.00 | A |
| R02 | 1000 | 900002 | 001 | 2027-01-21 | 80.00 | A |
| R03 | 1000 | 900003 | 001 | 2027-01-22 | -20.00 | A |
| R04 | 1000 | 900004 | 001 | 2027-01-23 | 50.00 | A |
| R05 | 1000 | 900005 | 001 | 2027-01-24 | 30.00 | C |
| R06 | 1000 | 900006 | 001 | 2027-01-24 | -30.00 | C |
| R07 | 2000 | 900001 | 001 | 2027-01-25 | 40.00 | A |
| R08 | 2000 | 900008 | 001 | 2027-01-31 | 25.00 | B |

R01 và R07 trùng DocumentID/ItemID nhưng khác công ty. Nếu dùng số tài liệu đơn lẻ làm khóa đích, một dòng có thể ghi đè dòng còn lại.

Các số kiểm soát S0:

```text
Physical rows = distinct business keys = 8
Positive amount = 100 + 80 + 50 + 30 + 40 + 25 = 325.00 EUR
Negative amount = -20 - 30 = -50.00 EUR
Net amount = 325 - 50 = 275.00 EUR
Company 1000 = 210.00 EUR; company 2000 = 65.00 EUR
Group A = 250.00 EUR; group B = 25.00 EUR; group C = 0.00 EUR
```

Nhóm C có tổng 0 nhưng vẫn có hai dòng cần tồn tại. Không được coi một nhóm tổng 0 là nhóm không có dữ liệu.

### 4.3. Năm thay đổi giữa S0 và S1

Đến Q1, nhãn thời gian `2027-02-01T00:10:00Z`, nguồn đã có năm thay đổi logic sau. Mỗi thay đổi được áp đúng một lần theo thứ tự hợp lệ trong bộ thử.

| Sự kiện logic | Loại | Khóa liên quan | Nội dung mới | Tác động lên tổng hiện trạng |
| --- | --- | --- | --- | --- |
| E01 | Update amount | R02 | 80.00 thành 95.00 EUR, PostingDate giữ 21/01 | +15.00 EUR |
| E02 | Delete bản ghi vận hành | R04 | Khóa không còn trong hiện trạng S1 | -50.00 EUR |
| E03 | Insert điều chỉnh âm | R09: công ty 1000, 900009/001 | -100.00 EUR, PostingDate 31/01, nhóm A; liên quan R01 | -100.00 EUR; R01 vẫn tồn tại |
| E04 | Insert | R10: công ty 1000, 900010/001 | +60.00 EUR, PostingDate 01/02, nhóm B | +60.00 EUR |
| E05 | Update thuộc tính | R07 | Nhóm A thành B; amount vẫn 40.00 EUR | 0.00 EUR; nhóm thay đổi |

Đây là các thao tác logic của lớp chuẩn hóa trong fixture, không phải cấu trúc payload CDC, ODP hay record mode chuẩn của SAP. Trên tuyến thật phải đọc operation/ảnh theo tài liệu nguồn và consumer.

S1 phải có:

```text
Keys = {R01, R02, R03, R05, R06, R07, R08, R09, R10}
Rows = distinct keys = 9
R02 amount = 95.00; R04 absent; R07 group = B
R01 amount = +100.00 and R09 amount = -100.00 both present
Net = 275 + 15 - 50 - 100 + 60 = 200.00 EUR
Positive = 350.00 EUR; negative = -150.00 EUR
Company 1000 = 135.00 EUR; company 2000 = 65.00 EUR
Group A = 100 + 95 - 20 - 100 = 75.00 EUR
Group B = 40 + 25 + 60 = 125.00 EUR
Group C = 30 - 30 = 0.00 EUR, with two keys retained
```

Tổng không đổi khi R07 đổi nhóm, nhưng báo cáo theo nhóm phải thay đổi. Chỉ so 200 EUR không chứng minh E05 đã tới đích.

### 4.4. Chạy full S1: phải chốt chính sách đích

**Nhánh F1 — full snapshot được xác minh và công bố thay thế đúng phạm vi.** Candidate đọc đủ chín khóa S1, kiểm tra các số kiểm soát rồi thay phiên công bố của phạm vi đã duyệt. Kết quả đúng là chín khóa/200 EUR. Cách hiện thực cần bảo vệ người đọc khỏi candidate chưa đầy đủ; bài không yêu cầu xóa toàn bộ dữ liệu đích trước khi đọc xong.

**Nhánh F2 — chỉ upsert chín dòng S1 lên bảng đang giữ S0, không xử lý dòng biến mất.** R02, R07 được cập nhật, R09/R10 được thêm, nhưng R04 vẫn còn vì không nhận tombstone và không có đối chiếu snapshot đầy đủ. Kết quả sai:

```text
10 keys = the 9 keys of S1 plus R04
Net = 200 + 50 = 250.00 EUR
```

**Nhánh F3 — append toàn bộ S1 sau S0.** Bảng vật lý giữ cả hai snapshot mà không có phiên để phân biệt khi tổng hợp:

```text
Physical rows = 8 + 9 = 17
Distinct business keys across both snapshots = 10
Net if summed without snapshot selection = 275 + 200 = 475.00 EUR
```

Nếu sản phẩm là kho snapshot có `SnapshotID`, giữ cả S0 và S1 có thể đúng. Nhưng báo cáo phải chọn một phiên, không cộng chúng như hai tập giao dịch độc lập. F3 sai trong hợp đồng bảng hiện trạng, không phải mọi cách lưu snapshot đều sai.

Trong replication flow tới database table, thiết lập Delete All Before Loading và hành vi upsert ảnh hưởng cách xử lý dữ liệu đích đã có. Phải xem đúng target và cấu hình; không suy “Initial Only” tự động đồng nghĩa append hoặc thay snapshot nguyên tử. Tham khảo phần run settings được dẫn ở mục 3.3 trước khi triển khai.

### 4.5. Initial rồi delta với ảnh sau thay đổi

Bắt đầu từ S0 hợp lệ, áp các ảnh sau và xóa theo khóa:

```text
Start: S0 = 275.00 EUR, 8 keys
E01: set R02 = 95.00, not add 95.00 -> 290.00, 8 keys
E02: remove R04 by its full key          -> 240.00, 7 keys
E03: insert R09 = -100.00                -> 140.00, 8 keys
E04: insert R10 = +60.00                 -> 200.00, 9 keys
E05: set R07 group = B, amount = 40.00   -> 200.00, 9 keys
```

Lỗi phổ biến là append after-image R02=95 bên cạnh bản cũ 80. Nếu các thay đổi còn lại được áp đúng, kết quả sai là `200 + 80 = 280 EUR`, với mười dòng vật lý nhưng chỉ chín khóa khác nhau. Nếu còn bỏ qua delete R04 thì thành `330 EUR`, mười một dòng và mười khóa khác nhau. Không sửa bằng một dòng “điều chỉnh kỹ thuật -80”; phải sửa cách áp ảnh theo hợp đồng.

Nếu nguồn cung cấp **lượng thay đổi có ngữ nghĩa cộng** thay vì ảnh sau, biến động tiền của fixture là `+15 -50 -100 +60 +0 = -75 EUR`. Khi đó `275 -75 = 200`. Nhưng không được lấy payload amount của after-image cộng như lượng thay đổi. Trong năm sự kiện trên, các ảnh có amount mới cộng thành `95 -100 +60 +40 = 95 EUR`, không phải -75.

Bằng chứng cần chứng minh cả lớp nguồn và lớp đích đang hiểu cùng một representation. Một flow ở trạng thái Active chỉ phản ánh trạng thái vận hành theo cấu hình, không thay số kiểm soát này. Với run setting On Delta Interval, flow có thể chạy dài hạn; với At Scheduled Time, flow xử lý delta sẵn có rồi hoàn tất. Vì vậy, một lần chạy kết thúc không tự là lỗi capture, cũng như Active không tự là bằng chứng current state đã đúng; phải đối chiếu đúng run setting, biên xử lý và candidate.

### 4.6. Delta Only trên đích rỗng: có thay đổi nhưng thiếu hiện trạng

Giả sử một nhánh delta-only bắt đầu nhận E01–E05 trên đích rỗng và lớp chuẩn hóa xử lý after-image bằng upsert, delete khóa chưa có không tạo dòng. Khi đó đích chỉ có:

```text
R02 = 95.00
R07 = 40.00, group B
R09 = -100.00
R10 = 60.00
Total = 95.00 EUR; 4 keys
```

Các khóa không thay đổi R01/R03/R05/R06/R08 không xuất hiện, dù chúng thuộc hiện trạng cần báo cáo. Tổng của năm khóa thiếu là `100 -20 +30 -30 +25 = 105 EUR`. Vì vậy `95 +105 = 200`, nhưng hệ thống không được tự cộng 105 từ trí nhớ người thử để công bố số chính thức.

Một log thay đổi có thể hợp lệ khi chỉ chứa E01–E05. Lỗi ở đây là dùng nó như bảng hiện trạng đầy đủ mà không có baseline. Nếu nghiệp vụ thực sự chỉ cần quan sát các sự kiện kể từ Q0, phải đổi tên và hợp đồng sản phẩm, đồng thời không gọi 95 EUR là tổng hiện trạng S1.

### 4.7. Replay và mất cặp triệt tiêu

Các phép thử sau độc lập, mỗi phép bắt đầu lại từ trạng thái được nêu:

- **Replay ảnh sau:** từ S1 đúng, nhận lại đúng E01–E05. Với xử lý hiện trạng theo khóa, thứ tự/phiên phù hợp và cơ chế phát hiện replay đã kiểm chứng, kết quả vẫn chín khóa/200 EUR; R04 vẫn vắng. Không tự khẳng định mọi pipeline có exactly-once chỉ vì một lần thử này qua.
- **Replay lượng cộng không kiểm soát:** từ 200 EUR, cộng lại nguyên lượng thay đổi -75 EUR sẽ thành 125 EUR. Cần định danh lần nhận/sự kiện hoặc cơ chế commit/tiếp tục đúng tuyến, không cộng lại mù.
- **Mất hai dòng triệt tiêu:** từ fixture S1, bỏ R05 và R06. Tổng vẫn 200 EUR nhưng chỉ còn bảy khóa; tổng dương còn 320, âm -120. Phép thử tổng thuần sẽ bỏ lọt lỗi.

Định danh log, checkpoint và thời hạn giữ thay đổi phải theo cơ chế sản phẩm. Không sửa offset hoặc khởi tạo lại subscriber để “làm sạch lỗi” trước khi xác định ảnh hưởng tới tính liên tục và quy trình được phép.

### 4.8. Quyết định lựa chọn và hồ sơ bàn giao đã điền

Với đúng yêu cầu `LOAD-CHOICE-V1`, lựa chọn có cơ sở là **C: initial rồi delta bằng cơ chế CDC đã được chứng minh trong tình huống**. A không đáp ứng 15 phút với dữ kiện thử tải đã cho. B chưa đáp ứng yêu cầu xóa; chỉ được xem xét lại khi có phương án bổ sung được hỗ trợ và được kiểm chứng.

Bốn quyết định thiết kế và lý do:

1. **Giữ baseline đầy đủ trước khi công bố hiện trạng.** Delta-only bỏ năm khóa không đổi; sự kiện mới không thay lịch sử cần có.
2. **Khóa đủ, áp after-image theo trạng thái thay vì append.** R01/R07 phải cùng tồn tại; R02=95 thay 80, không tạo phát sinh 95 mới.
3. **Phân biệt delete vận hành với điều chỉnh âm.** E02 bỏ R04 khỏi hiện trạng, còn E03 giữ R01 và R09 để không đánh mất lịch sử nghiệp vụ của đối tượng mẫu.
4. **Candidate qua cổng khóa/dấu/nhóm/quyền rồi mới công bố.** Tổng 200 có thể che mất R05/R06 hoặc việc R07 chưa đổi nhóm.

Phiếu `LOAD-CHOICE-V1-ACCEPT` có các cổng sau. Các quan sát là mô phỏng để minh họa cách kết luận, không phải kết quả runtime SAP thật.

| Cổng | Given — đầu vào | When — thao tác | Then — kỳ vọng và kết luận mô phỏng |
| --- | --- | --- | --- |
| G1 — hỗ trợ | Hồ sơ edition/release/object/interface/consumer của C | So metadata và mode với tài liệu chính thức | Đủ hồ sơ cho đúng tuyến mẫu; chưa suy rộng sang CDS khác |
| G2 — initial | S0 theo Q0; nguồn và quyền trong phạm vi | Nạp candidate initial và đối chiếu | 8 dòng/8 khóa, 275 EUR, dương 325/âm -50; PASS fixture |
| G3 — liên tục | Thay đổi E01–E05 thuộc đoạn nối Q0→Q1 | Chạy quy trình initial/catch-up được hỗ trợ | Không mất E01/E02 dù xảy ra trong thời gian initial; đủ S1 sau catch-up |
| G4 — trạng thái | S0 hợp lệ cùng bộ E01–E05 | Áp thay đổi và đọc current state | 9 khóa/200 EUR; R02=95, R04 vắng, R01/R09 cùng có, R07 nhóm B |
| G5 — replay | S1 đúng, cùng lô thay đổi đã nhận | Chạy lại theo cơ chế phục hồi được phép | Vẫn 9 khóa/200; không biến thành 125/280/330 EUR |
| G6 — tiêu thụ | U1000 chỉ được công ty 1000; UALL được hai công ty | Đọc báo cáo và export tại S1 | U1000 có 7 khóa/135 EUR; UALL 9 khóa/200; không lộ khóa công ty 2000 cho U1000 |
| G7 — công bố | Candidate có đủ kiểm tra và bằng chứng độ mới | Duyệt phiên báo cáo | Chỉ PASS phần fixture; SLA runtime còn cần đo đầy đủ tải nguồn–đích–mô hình–báo cáo |

Để tách số kỳ vọng khỏi kết quả quan sát, phiếu lưu thêm ba dòng mẫu sau. Đây là quan sát **giả lập có chủ đích**, không phải log của tenant SAP; dữ kiện nguồn vẫn là S0/S1 đã cho.

| Lượt kiểm và phạm vi | Quan sát giả lập | Quyết định và bước tiếp theo |
| --- | --- | --- |
| G4-bad: C-bad chỉ thiếu E02 | Có R04=50, 10 khóa/250 EUR, công ty 1000=185 và 2000=65 | FAIL tính đúng hiện trạng; lưu bằng chứng R04, chưa công bố candidate |
| G4-R: sửa đường nhận/áp E02 theo thủ tục được duyệt, bắt kịp cùng Q1 | R04 vắng; 9 dòng/9 khóa, 200 EUR, công ty 135/65, nhóm A75/B125/C0; R05/R06 và R01/R09 đều còn | PASS retest fixture sau sửa, không xóa tay một dòng để giả chứng minh đường truyền đã đúng |
| G5-R: từ trạng thái đã sửa, nhận lại cùng E01–E05 qua cơ chế hiện trạng đã kiểm chứng | Vẫn 9 dòng/9 khóa, R02=95 và R07 nhóm B; 200 EUR, dương350/âm-150 | PASS replay trong phạm vi lô/biên đã thử; không suy ra exactly-once hoặc mọi dạng phục hồi |

Bằng chứng G3 về đoạn nối phải gắn với định danh request/checkpoint và quy trình của tuyến thật. Nhãn Q0/Q1 và phép tính fixture không tự chứng minh rằng một connector đã giữ mọi thay đổi trong lúc initial chạy. Chưa chạy môi trường thì phần hỗ trợ đối tượng, liên tục thực tế, quyền runtime và SLA đầu-cuối vẫn ghi NOT_TESTED; chỉ phần oracle/fixture được kết luận PASS. Không ký production từ ba quan sát mô phỏng này.

**Nhánh ngoại lệ thiếu delete:** thử C-bad có E01/E03/E04/E05 nhưng bỏ E02. Kết quả mười khóa/250 EUR. Quyết định FAIL hiện trạng; giữ phiên công bố trước, truy vết R04 và cơ chế xóa của tuyến. Khi sửa, chạy lại ca và xác nhận chín khóa/200, không xóa tay R04 rồi coi pipeline đã đạt.

**Nhánh ngoại lệ mất tính liên tục:** giả định hợp đồng vận hành chỉ giữ được thay đổi 36 giờ, nhưng pipeline ngừng 48 giờ và không còn bằng chứng bắt kịp. Các số giờ này là giả định của tình huống, không phải mặc định SAP. Quyết định HOLD tính đầy đủ; không tiếp tục từ checkpoint mới nhất rồi ký số hiện trạng. Lập phương án tái đồng bộ/nạp lại theo quy trình hỗ trợ, đối chiếu cùng mốc và thử lại trước khi công bố.

Hồ sơ bàn giao giữ contract, danh mục nguồn/mode, manifest S0/S1, tập khóa, số kiểm soát từng công ty/nhóm, kết quả replay, danh tính thử, thời điểm và giới hạn. Người xác nhận nguồn chịu trách nhiệm bằng chứng hỗ trợ; người tích hợp chịu trách nhiệm chuỗi nhận/áp thay đổi; người kiểm thử đối chiếu độc lập; chủ báo cáo chấp nhận phạm vi độ mới và điều kiện công bố. Đây là phân công học tập, không phải tên role chuẩn của SAP.

## 5. Độ mới, tải và khả năng phục hồi là phần của lựa chọn

### 5.1. Không lấy khoảng poll làm cam kết đầu-cuối

Độ trễ từ thay đổi nguồn tới người xem có thể gồm:

```text
source commit -> eligible for capture -> extracted/transported
-> committed in target -> transformed/model ready
-> report refresh/query -> accepted publication visible
```

Một interval 5 phút không tự chứng minh SLA 5 phút. Phải cộng thời gian thực hiện, hàng đợi, lỗi thử lại và cập nhật lớp tiêu thụ. Trong Datasphere, hành vi interval của replication flow còn phụ thuộc hoàn tất đợt trước theo cấu hình được tài liệu hóa; không lập lịch lý tưởng rồi bỏ qua thời lượng xử lý. Tham khảo run settings ở mục 3.3.

Trong tình huống, số “delta tối đa 7 phút” chỉ có giá trị cho điều kiện thử đã nêu. Nếu SAC import refresh chạy mỗi giờ thì báo cáo người dùng vẫn không đáp ứng 15 phút, dù bảng Datasphere đã cập nhật. Nếu kết nối live, vẫn cần đo đường query/mô hình và việc công bố, không mặc định là tức thời.

Các phép đo nên giữ:

- Mốc commit hoặc mốc nguồn có ý nghĩa được xác nhận; không tự thay bằng PostingDate.
- Mốc thay đổi đã nhận và mốc dữ liệu đích đủ điều kiện dùng.
- Phiên model/report và thời điểm số mới thực sự đọc được.
- Độ trễ lớn nhất, phân bố theo loại thay đổi và khoảng quan sát.
- Khối lượng nguồn/thay đổi, thời gian hệ thống bận và các giới hạn của thử nghiệm.

Nếu chỉ có LoadedAt tại đích, có thể đo tuổi lần nạp, nhưng chưa chứng minh độ trễ từ commit nguồn hoặc dữ liệu đầy đủ đến đâu.

### 5.2. Initial lâu không có nghĩa delta không phù hợp

Initial 80 phút có thể được chấp nhận trong cửa sổ triển khai bốn giờ, trong khi các lần cập nhật sau đó phải đáp ứng 15 phút. Đó là hai điều kiện khác nhau. Không bác C chỉ vì initial quá 15 phút nếu hợp đồng phân biệt rõ giai đoạn khởi tạo.

Ngược lại, initial hoàn tất không có nghĩa báo cáo đã “hiện tại”. Phải catch-up các thay đổi phát sinh trong lúc nạp và xác minh điểm nối. Một ảnh 80 phút trước được công bố ở phút 81 không đạt yêu cầu số mới nếu backlog chưa được xử lý.

Không tự lắp ghép một tác vụ full và một tác vụ delta-only tách rời mà không có cơ chế nối được hỗ trợ. Mục tiêu cần chứng minh là không gap và không áp lặp sai, không phải có hai job màu xanh.

### 5.3. Timestamp incremental chỉ an toàn trong phạm vi đã chứng minh

Với phương án B, cần kiểm trường mốc có phản ánh mọi update cần thiết, độ chính xác, timezone, biên lấy dữ liệu và thay đổi commit muộn. Dòng có PostingDate 21/01 có thể đổi amount ở 01/02 như R02. Lọc “ngày ghi sổ sau lần nạp trước” sẽ bỏ lỡ nó.

Safety window có thể làm đọc chồng, nhưng đọc chồng cần cách áp không làm nhân dữ liệu. Với lượng cộng, việc cộng lại các dòng đã lấy trong cửa sổ chồng có thể làm sai tiền. Một timestamp cũng không chứng minh biết khóa nào đã bị xóa khỏi nguồn. Tài liệu generic delta của BW mô tả safety intervals và khác biệt cách cập nhật; chỉ áp điều kiện tương ứng đúng loại delta và phiên bản.

Đừng gọi một bản ghi thiếu timestamp là “không đổi”. Phải có quy tắc chất lượng và ngoại lệ: dừng/chặn phạm vi, bổ sung từ nguồn có thẩm quyền hoặc thay chiến lược được duyệt. Không lấp bằng LoadedAt rồi nói đã theo dõi đầy đủ thay đổi nguồn.

### 5.4. Chốt hành vi khi gián đoạn trước khi chọn

Một nguồn có delta nhưng không có cách phục hồi trong mức gián đoạn dự kiến có thể chưa phù hợp. Hồ sơ cần chỉ rõ:

- Mốc nào chứng minh dữ liệu đã áp xong, không chỉ đã tải xuống.
- Khi request bị thử lại, nguồn trả lại gì và đích phân biệt ra sao.
- Khi thay filter/phạm vi, dữ liệu lịch sử mới thuộc phạm vi được bù thế nào.
- Khi retention bị vượt, ai quyết định reinitialization và bộ số nào bị giữ lại.
- Khi schema hoặc semantics thay đổi, những phép thử nào phải chạy lại.
- Khi nguồn ngừng có kế hoạch, quy trình pause/stop/resume cần theo tài liệu nào.

Không thực hiện các thao tác thay đổi trạng thái thật chỉ để minh họa. Phần thực hành của bài dùng fixture; trên hệ thống thật cần cửa sổ được phép, phạm vi nhỏ, kế hoạch hoàn nguyên và bằng chứng.

## 6. Bộ ca kiểm thử để bác bỏ một lựa chọn sai

Mỗi ca dưới đây độc lập trừ ca ghi rõ bắt đầu từ S1. Không cộng delta giữa các ca lỗi để suy một tổng lỗi chung.

| Ca | Thiết lập và thao tác | Kết quả mong đợi | Lỗi bị phát hiện |
| --- | --- | --- | --- |
| T01 | Full initial đúng phạm vi S0 | 8 dòng/8 khóa; 275 EUR; công ty 210/65 | Sai phạm vi, khóa hoặc dấu ngay từ nền |
| T02 | Nạp full S1 vào candidate rồi công bố đúng phạm vi | 9 khóa/200; R04 vắng | Full không đủ tập hoặc sai chuyển phiên |
| T03 | Upsert full S1 lên S0 nhưng không xử lý dòng biến mất | Nhận diện sai 10 khóa/250 và FAIL | Nhầm upsert với full replacement |
| T04 | Append S1 sau S0 trong bảng hiện trạng | Nhận diện sai 17 dòng/10 khóa/475 và FAIL | Cộng các snapshot |
| T05 | Initial + E01–E05 đúng semantics | S1: 9 khóa/200, dương 350/âm -150 | Bỏ update/delete/nhóm |
| T06 | Append R02=95, các thay đổi khác đúng | Sai 10 dòng/9 khóa/280; phải FAIL | After-image bị coi là phát sinh mới |
| T07 | Bỏ E02, các thay đổi khác đúng | Sai 10 khóa/250; phải FAIL | Delta không bao phủ delete |
| T08 | Delta-only từ rỗng, nhận E01–E05 theo nhánh mô tả | Chỉ 4 khóa/95, không được chứng nhận current state | Thiếu baseline/lịch sử |
| T09 | Từ S1, replay E01–E05 bằng cơ chế hiện trạng đã kiểm chứng | Vẫn 9 khóa/200 và đúng R07 nhóm B | Áp lặp sai hoặc checkpoint sai |
| T10 | Từ 200, cộng lại lượng delta -75 không kiểm soát | Nhận diện sai 125; phải FAIL | Replay additive |
| T11 | Từ fixture S1, bỏ R05/R06 | 7 khóa, net vẫn 200; dương 320/âm -120; FAIL | Tổng thuần che mất dòng |
| T12 | Chỉ đổi R07 nhóm A→B | Amount R07 giữ 40; nhóm cập nhật đúng, không tạo giao dịch mới | Không bắt thay đổi thuộc tính |
| T13 | U1000 đọc S1 | 7 khóa/135 EUR; không có R07/R08 | Quyền người xem bị bỏ qua |
| T14 | Update R02 giữ PostingDate cũ | Vẫn nhận 95 sau update trong phạm vi | Dùng ngày nghiệp vụ làm watermark |
| T15 | Candidate chưa đọc đủ trang/batch | Không công bố là full hoàn chỉnh | Job thành công nhưng thiếu phạm vi |
| T16 | Ngừng quá retention giả định, mất bằng chứng liên tục | HOLD; không ký current state đầy đủ; lập phương án hỗ trợ | Tiếp tục mù sau gap |

Có thể bổ sung ca nguồn không có thay đổi. Một lần delta không trả dòng có thể là đúng nếu checkpoint và nguồn đã được xác minh; không được kết luận “nguồn không đổi” chỉ từ zero rows khi kết nối hoặc quyền đang lỗi.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả hoặc dấu hiệu | Cách sửa có bằng chứng |
| --- | --- | --- |
| Xem full/delta/CDC là ba lựa chọn cùng cấp | Chọn CDC nhưng không có baseline hoặc target semantics | Ghi riêng phạm vi đọc, cơ chế capture và cách áp đích |
| Chọn theo connection thay vì source object | Initial chạy được nhưng không có mode/thay đổi cần thiết | Kiểm edition/release/object/interface/consumer và phép thử đúng tuyến |
| Dùng Delta Only để tiết kiệm thời gian initial | Tình huống chỉ có 4 khóa/95 thay vì 9/200 | Nạp baseline và nối thay đổi bằng quy trình hỗ trợ, hoặc đổi hợp đồng sang log mới |
| Full + upsert được gọi là thay snapshot | R04 còn, tổng 250 | Chứng minh snapshot đủ và xử lý dòng biến mất theo phạm vi được duyệt |
| Append after-image | R02 cũ/mới cùng tồn tại, tổng 280 | Áp ảnh sau theo khóa và thứ tự phù hợp, kiểm count vật lý/khóa |
| Cộng lại lượng additive khi retry | 200 thành 125 | Dùng cơ chế commit/replay/định danh đúng hợp đồng, thử lại độc lập |
| Dùng PostingDate làm mốc đổi | R02 thay amount nhưng không được nhận | Xác minh cột/cơ chế thay đổi thực, không đổi nghĩa ngày nghiệp vụ |
| Coi dòng âm là delete | R01 hoặc R09 bị loại sai | Giữ loại thao tác và ngữ nghĩa nghiệp vụ riêng; đối chiếu cặp điều chỉnh |
| Chỉ so net | Mất R05/R06 mà tổng vẫn 200 | So khóa, count, dương/âm, tiền theo khóa và nhóm |
| Coi interval là SLA | Bảng mới nhưng story vẫn cũ hoặc backlog tăng | Đo từ mốc nguồn có ý nghĩa tới phiên báo cáo được chấp nhận |
| Mất log rồi lấy checkpoint mới nhất | Không biết các thay đổi trong gap | HOLD đầy đủ, tái đồng bộ theo quy trình hỗ trợ rồi nghiệm thu lại |
| Mở rộng filter nhưng chỉ nhận delta mới | Thiếu khóa lịch sử vốn không đổi | Lập kế hoạch bù baseline cho phạm vi mới, không tự coi filter mới đã đầy đủ |
| CDC tự được coi là bảo mật end-to-end | Tài khoản kết nối rộng làm người xem thấy quá quyền | Kiểm nguồn, raw, model/report/export theo danh tính và phạm vi riêng |
| “Sửa số để khớp” thay vì sửa pipeline | Số cuối đẹp nhưng không truy được dòng | Giữ bằng chứng lỗi và thử lại sau sửa semantics, không bù tay tiền |

## Bài thực hành

Các bài độc lập. Trừ khi có ghi khác, dùng `LOAD-CHOICE-V1`, dữ liệu EUR và toàn bộ tập khóa trong fixture. Không cần hệ SAP thật để tính; các bước cấu hình thật phải được kiểm chứng riêng.

### Bài 1 — Phân loại ba lớp quyết định

Một hồ sơ ghi: “Initial and Delta; CDC từ nguồn; đích lưu ảnh hiện trạng theo khóa”. Hãy xác định câu nào mô tả phạm vi nạp, câu nào mô tả cơ chế phát hiện và câu nào mô tả cách áp dữ liệu. Nêu bốn bằng chứng còn thiếu trước khi ký triển khai cho một CDS cụ thể.

### Bài 2 — Chọn phương án và nêu điều kiện

Dùng ba ứng viên A/B/C ở mục 4.1. Báo cáo yêu cầu toàn bộ hiện trạng, phản ánh delete và độ mới 15 phút sau giai đoạn khởi tạo. Hãy chọn một ứng viên có cơ sở, giải thích vì sao hai ứng viên còn lại chưa đạt và nêu khi nào A có thể trở thành lựa chọn hợp lý.

### Bài 3 — Tính ba kiểu full

Bắt đầu từ S0. Tính kết quả của: a) công bố full snapshot S1 đã kiểm chứng; b) upsert S1 nhưng không xóa R04; c) append S1 sau S0 rồi SUM toàn bảng. Với mỗi nhánh, ghi số dòng vật lý, số khóa khác nhau và tổng tiền. Đánh giá chúng theo hợp đồng current state.

### Bài 4 — Delta Only và after-image

Đích rỗng nhận E01–E05 theo quy ước upsert ảnh sau, delete khóa chưa có không tạo dòng. Tính tập khóa/tổng. Sau đó xét một pipeline khác có S0 nhưng append R02=95, còn các thay đổi khác áp đúng. Tính sai lệch và nêu hai tiêu chí nghiệm thu có thể bắt hai lỗi này.

### Bài 5 — Replay, dòng âm và tổng đúng

Ba ca độc lập: a) từ S1 đúng, replay ảnh sau bằng cơ chế hiện trạng đã kiểm chứng; b) từ 200 cộng lại lượng additive -75; c) từ S1 bỏ R05/R06. Tính kết quả, giải thích vì sao không xóa R01 khi có R09 và nêu bộ số kiểm soát đủ để bác ca c.

### Bài 6 — Chứng từ đến muộn và phục hồi

Sau S1 xuất hiện R11 thuộc công ty 1000, khóa mới `900011/001`, amount +10 EUR, nhóm A, PostingDate 25/01/2027 nhưng commit sau Q1. Không có thay đổi nào khác. Tính hiện trạng S2 và kết quả U1000. Một nhóm dùng `PostingDate > 01/02/2027` để nhận delta sẽ có vấn đề gì? Viết một điều kiện Given–When–Then cho R11 và một điều kiện cho tình huống mất log vượt retention giả định.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án sáu bài thực hành</summary>

**Bài 1.** Initial and Delta mô tả khởi tạo rồi tiếp tục nhận thay đổi; CDC mô tả cơ chế phát hiện; ảnh hiện trạng theo khóa mô tả cách biểu diễn/áp ở đích. Bằng chứng cần gồm đúng edition/release/object/interface/consumer và load mode, hạt/khóa, khả năng insert/update/delete, representation của ảnh, điểm nối initial–delta, quyền và replay/phục hồi. Nêu bốn mục có nội dung kiểm chứng là đạt, không chỉ chép “kiểm tra kết nối”.

**Bài 2.** Chọn C có điều kiện, vì hồ sơ tình huống đã chứng minh các loại thay đổi và tối đa 7 phút trong thử nghiệm giả lập, nhưng triển khai thật vẫn cần bằng chứng đầy đủ theo phạm vi. A có full 80 phút nên không đáp ứng 15 phút theo dữ kiện đã cho; B thiếu delete nên chưa đáp ứng hiện trạng. A hợp lý nếu chủ báo cáo duyệt một phiên/ngày, cửa sổ/tải nguồn đủ và cơ chế snapshot đầy đủ được nghiệm thu. Không giảm yêu cầu ngầm hoặc khẳng định CDC luôn nhanh trên mọi hệ thống.

**Bài 3.** a) 9 dòng/9 khóa/200 EUR, đúng phạm vi. b) 10 dòng/10 khóa/250, còn R04, sai. c) 17 dòng/10 khóa/475, sai với current state; giữ hai snapshot chỉ hợp lệ khi có định danh phiên và báo cáo chọn đúng một phiên. a) vẫn cần so giá trị từng khóa và nhóm; tổng 200 đơn lẻ chưa đủ.

**Bài 4.** Delta-only có R02/R07/R09/R10, tổng 95, bốn khóa, thiếu năm khóa không thay đổi. Pipeline append after-image trên S0 trả 280 EUR, mười dòng vật lý/chín khóa, sai +80. GWT mẫu thứ nhất: Given S0 và mọi thay đổi Q0→Q1 đã xác nhận, When công bố current state S1, Then phải đủ chín khóa và 200 EUR, không chấp nhận bốn khóa/95. Thứ hai: Given R02 ban đầu 80 và after-image mới 95, When áp E01 đúng một lần hoặc replay hợp lệ, Then chỉ một R02 có 95, không tồn tại đồng thời 80/95 trong bảng hiện trạng.

**Bài 5.** a) Giữ chín khóa/200 và đúng các trạng thái. b) 125, sai -75. c) Bảy khóa/net200/dương320/âm-120, sai đầy đủ so với chín khóa/dương350/âm-150. R09 là điều chỉnh âm có khóa riêng, không phải chỉ báo xóa R01. Cần tập khóa kỳ vọng, count vật lý/khóa, amount và nhóm từng khóa, dương/âm và subtotal công ty/nhóm; không chỉ một tổng ròng.

**Bài 6.** S2 có mười khóa, dương360/âm-150/net210 EUR; công ty1000 có tám khóa/145, công ty2000 vẫn hai khóa/65; nhóm A85/B125/C0. U1000 chỉ được tám khóa/145. Bộ lọc PostingDate sau 01/02 bỏ R11 vì ngày nghiệp vụ cũ, dù commit mới; nó cũng không phải cơ chế phát hiện mọi update/delete. GWT: Given S1/Q1 hợp lệ và R11 commit sau Q1 trong cùng phạm vi, When cơ chế thay đổi được hỗ trợ bắt kịp Q2, Then R11 xuất hiện đúng một lần, mười khóa/210 và U1000 tám khóa/145. Ca mất log: Given khoảng gián đoạn vượt thời hạn giữ thay đổi đã xác minh và chưa chứng minh liên tục, When yêu cầu công bố current state mới, Then HOLD tính đầy đủ, giữ phiên trước có nhãn thời điểm đúng và yêu cầu phương án tái đồng bộ được hỗ trợ/đối chiếu lại; không ghi số thiếu là tổng chính thức.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “CDC” chưa trả lời được câu hỏi đích đã có đủ dữ liệu lịch sử chưa?
2. Có extraction enabled và có preview khác gì với được chứng nhận delta trên một tuyến cụ thể?
3. Khi nào số 95 là ảnh hiện trạng, khi nào số 15 mới là lượng cộng?
4. Vì sao full + upsert có thể giữ một dòng nguồn đã xóa?
5. Một lần delta trả zero rows có luôn nghĩa là nguồn không đổi không?
6. Cần kiểm điều gì trước khi hứa báo cáo cập nhật 15 phút, dù poll là 5 phút?
7. Sau khi mất tính liên tục, vì sao không chỉ đổi checkpoint rồi tiếp tục?

<details>
<summary>Mở gợi ý trả lời tự kiểm tra</summary>

1. CDC là cách phát hiện/thu nhận thay đổi. Nếu bỏ initial, các khóa cũ không thay đổi có thể không tới đích; nếu không lưu lịch sử phiên, CDC cũng không tự cho khả năng tái hiện mọi số cũ.
2. Extraction/preview chỉ là một phần bằng chứng. Cần đúng edition/release/object/interface/consumer, mode, khóa, representation, insert/update/delete, điểm nối, quyền và phục hồi; khả năng ở một đường không tự chuyển sang đường khác.
3. R02 mới bằng 95 sau khi từ 80 được sửa lên. Với after-image, set95 theo khóa; với lượng tăng đã chuẩn hóa có ngữ nghĩa cộng, +15. Không cộng cả 95 lẫn 15.
4. Upsert chỉ biết các khóa đang được đưa tới. Nếu full mới không chứa R04 và không có xử lý dòng biến mất của snapshot đầy đủ, bản R04 cũ có thể còn ở đích.
5. Không. Có thể thật sự không có thay đổi, nhưng cũng có thể lỗi quyền, kết nối, filter hoặc checkpoint. Phải phân biệt kết quả hợp lệ không đổi với không đọc được dữ liệu.
6. Đo từ mốc nguồn có ý nghĩa qua capture/transport/apply/transform đến báo cáo được chấp nhận; kiểm backlog, cao điểm, lỗi thử lại và lịch cập nhật lớp tiêu thụ. Interval không phải toàn bộ độ trễ.
7. Checkpoint mới không tái tạo các thay đổi đã mất. Phải xác minh khả năng phục hồi của nguồn/tuyến, chọn tái đồng bộ nếu cần và đối chiếu current state trước công bố, không che gap bằng nhãn “đã chạy thành công”.

</details>

## Checklist nghiệm thu lựa chọn cơ chế nạp

- [ ] Phạm vi nguồn và sản phẩm đích được định nghĩa, không lẫn current state với event log.
- [ ] Edition, release, object, interface, connection feature và consumer được ghi đúng.
- [ ] Nguồn và đích đều hỗ trợ mode; điều kiện object được kiểm riêng.
- [ ] Lịch sử ban đầu cần có đã được giải quyết, không dùng Delta Only trên đích rỗng để giả làm snapshot.
- [ ] Hạt và khóa đủ được thử với khóa gần trùng khác công ty/hệ thống.
- [ ] After-image, additive change và delete được phân biệt theo hợp đồng thực.
- [ ] Initial và delta có điểm nối được chứng minh, không gap hoặc áp lặp sai.
- [ ] Dòng âm nghiệp vụ không bị biến thành delete kỹ thuật.
- [ ] Update thuộc tính và thay đổi vào/ra filter có phép thử phù hợp.
- [ ] So đủ tập khóa, count, số có dấu, dương/âm, currency và subtotal.
- [ ] Replay và gián đoạn được thử bằng thủ tục được hỗ trợ, không xóa/sửa offset mù.
- [ ] Retention và điều kiện phải tái đồng bộ được ghi với nguồn bằng chứng, không tự dùng mặc định giả định.
- [ ] Độ mới được đo tới báo cáo/công bố, không chỉ khoảng poll hoặc LoadedAt.
- [ ] Quyền người xem, raw, model và export được kiểm theo đúng thiết kế.
- [ ] Candidate chưa đầy đủ không thay phiên công bố hợp lệ.
- [ ] Kết luận nêu giới hạn thử nghiệm, phần chưa xác nhận runtime và điều kiện đánh giá lại.

## Tài liệu tham khảo

Các nguồn chính thức sau dùng để kiểm chứng thuật ngữ và khả năng sản phẩm. Chọn đúng tài liệu/release theo hệ thống triển khai; fixture, hợp đồng, thời lượng, giả định retention và số liệu trong bài là thiết kế học tập, không phải dữ liệu hay benchmark SAP.

1. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): ma trận connection và load type; phải xét cả nguồn và đích. [Bản Markdown chính thức của SAP](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md).
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): initial/delta-only, target đã có dữ liệu và interval; không suy từ tên mode ra tính đầy đủ. [Bản Markdown chính thức của SAP](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md).
3. [SAP Help — SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a49a1e3cc50f4af89711d8306bdd8f26.html): các đường sử dụng nguồn và điều kiện extraction/CDS theo connection feature.
4. [SAP Help — Analytics Annotations, ABAP Platform](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/c2dd92fb83784c4a87e16e66abeeacbd.html?locale=en-US&state=PRODUCTION&version=202110.002): phân biệt cờ extraction và cơ chế CDC/mapping trong phạm vi phiên bản tài liệu.
5. [SAP Help — CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html): khảo sát nguồn hỗ trợ full và CDC; cần kiểm lại danh mục của release thực tế.
6. [SAP Help — Creating a Replication Flow for SQL Service Exposure](https://help.sap.com/docs/abap-cloud/abap-integration-connectivity/creating-replication-flow-for-sql-service-exposure): một tuyến riêng với đối tượng và điều kiện initial/delta tương ứng.
7. [SAP Help — Using Generic BW Deltas, SAP BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/cc3c3473cd93460b9ed506e7f25cd3a7.html): ngữ nghĩa delta cộng/ghi đè và safety intervals theo loại delta.
8. [SAP Help — Extractor RecordMode](https://help.sap.com/docs/SUPPORT_CONTENT/eim/3361405908.html): phân biệt các loại ảnh/record mode khi tiêu thụ dữ liệu extractor; không dùng ký hiệu fixture thay payload sản phẩm.
