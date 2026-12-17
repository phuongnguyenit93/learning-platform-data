# Kiểm tra ảnh hưởng của thay đổi cấu trúc nguồn đến delta

> **Trọng tâm bài học:** kiểm chứng một thay đổi cấu trúc nguồn bằng hợp đồng dữ liệu trước/sau, khả năng của đúng tuyến SAP và tập chứng từ có thể tính lại. **Nguyên tắc cốt lõi:** nhận được các delta mới không chứng minh dữ liệu cũ đã mang cấu trúc hoặc ngữ nghĩa mới; chỉ công bố sau khi đúng khóa, kiểu, lịch sử, phạm vi quyền và ranh giới tiếp tục.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại thay đổi cột, kiểu dữ liệu, khóa và ngữ nghĩa theo ảnh hưởng tới báo cáo và delta.
2. Đọc chênh lệch metadata ở nguồn, consumer và đích mà không coi tên cột giống nhau là tương thích.
3. Tính số kiểm soát trước/sau một thay đổi, phát hiện lịch sử chưa được điền, mất dòng, nhân dòng và mất độ chính xác.
4. Chọn kiểm chứng tiếp tục tại chỗ hoặc nạp lại có kiểm soát theo khả năng được hỗ trợ của tuyến cụ thể.
5. Lập hồ sơ nghiệm thu và phục hồi giữ phiên đã công bố, quan sát thất bại và điều kiện ký có phạm vi.

## 1. Cấu trúc đổi nhưng pipeline vẫn xanh có thể là một lỗi khó thấy

Một nhóm bổ sung trường kênh bán vào nguồn để quản lý muốn xem doanh thu theo kênh. Các lần delta sau đó vẫn thành công. Tổng doanh thu mới khớp với nguồn, nên nhóm kết luận thay đổi đã hoàn tất. Khi người dùng mở biểu đồ, hơn nửa giá trị lại nằm trong nhóm không xác định.

Không nhất thiết có lỗi cộng tiền. Có thể các dòng lịch sử chưa thay đổi nên chưa được gửi lại với cột mới. Bảng đích có đúng tiền nhưng chưa đủ dữ liệu để trả lời câu hỏi mới. Ngược lại, một thao tác chỉnh cấu trúc hoặc khởi động lại có thể khiến dữ liệu được tải lại; nếu consumer hiểu nhầm đó là giao dịch bổ sung thì tổng tăng gấp đôi.

Bài học tập trung vào việc kiểm tra **tác động tới dữ liệu và ranh giới delta**, không chỉ sửa một thông báo lỗi kỹ thuật. Những quyết định cần chốt là:

- Thay đổi có thật sự tương thích với tuyến đang dùng không?
- Dòng cũ cần mang giá trị mới nào, hay được phép để không xác định?
- Delta sau thay đổi còn định danh được đúng một dòng và đúng phiên không?
- Nếu phải khởi tạo lại, ai chứng minh không hở hoặc chồng đoạn dữ liệu?
- Báo cáo nào được phép tiếp tục hiển thị số cũ và với nhãn nào?

Toàn bộ mã đối tượng, generation, checkpoint và dữ liệu bên dưới là **giả lập do bài xây dựng**. Không phải payload SAP, không phải đối tượng chuẩn đã tồn tại, cũng không phải bằng chứng đã chạy trên một hệ thống SAP thật. Không thay đổi bảng hoặc bút toán đã hạch toán để tạo bộ thử này trên production.

### 1.1. Ba loại tương thích phải đánh giá riêng

| Loại tương thích | Câu hỏi kiểm tra | Ví dụ nhìn có vẻ ổn nhưng chưa đủ |
|---|---|---|
| Cấu trúc | Consumer và đích nhận được tên, kiểu, độ dài, nullability, khóa cần thiết không? | Cột mới xuất hiện trong editor nhưng chưa có ở metadata runtime |
| Ngữ nghĩa | Measure, đơn vị, vai trò ngày, hạt và bộ lọc vẫn trả cùng câu hỏi không? | Cột vẫn tên Amount nhưng đổi từ giá trị có dấu sang trị tuyệt đối |
| Liên tục dữ liệu | Baseline và chuỗi thay đổi trước/sau có ghép thành trạng thái đúng không? | Job mới chạy được nhưng bỏ các dòng chưa thay đổi từ trước ngày nâng cấp |

Một thay đổi có thể đạt loại thứ nhất và trượt hai loại còn lại. Cũng có trường hợp số liệu không đổi nhưng phải kiểm thử lại quyền vì cột mới làm lộ thêm thuộc tính nhạy cảm.

## 2. Phân loại thay đổi trước khi chọn cách xử lý

### 2.1. Lập bảng chênh metadata có thể kiểm chứng

Không chỉ ghi “source đã lên V2”. Ghi danh tính hệ nguồn, edition/release, object, connection, consumer, loại đích, chế độ tải và phiên bản mapping. Đối chiếu cả metadata mà consumer nhìn thấy, vì nó có thể chưa phản ánh định nghĩa vừa thay ở nguồn.

Mỗi trường cần kiểm ít nhất:

```text
Tên kỹ thuật và tên đích
Kiểu dữ liệu, độ dài, precision và scale
Cho phép null hay bắt buộc
Vai trò trong khóa và thứ tự/ánh xạ khóa
Cặp amount–currency hoặc quantity–unit
Nguồn gốc trường: lưu sẵn, tính toán, join hay giá trị mặc định
Vai trò ngày/thời gian, timezone và độ chính xác nếu liên quan
Có dùng trong bộ lọc tải, quyền, join hoặc phân nhóm không
Lịch sử phải được điền lại theo quy tắc nào
```

Đây là khung hồ sơ của dự án, không phải danh sách field bắt buộc của một API SAP. “Không đổi schema” chỉ có nghĩa khi đã xác định danh sách thuộc tính nào được so.

### 2.2. Ma trận thay đổi và rủi ro

| Thay đổi | Vì sao cần kiểm tra delta? | Ca phải có trước khi ký |
|---|---|---|
| Thêm cột nullable không thuộc khóa | Dòng cũ có thể chưa mang giá trị mới | Một dòng lịch sử không thay đổi; count giá trị thiếu; nhóm trước/sau |
| Thêm cột bắt buộc | Bản ghi cũ hoặc sự kiện đang chờ có thể thiếu cột | Sự kiện cũ được đọc lại; hành vi chặn thay vì tự lấp 0 |
| Đổi tên hoặc bỏ cột | Mapping, filter, quyền hoặc consumer phía sau còn tham chiếu tên cũ | Lần delta đầu, export, mô hình và truy vấn phụ thuộc |
| Tăng/giảm precision hoặc scale | Có thể mất phần lẻ, tràn hoặc đổi số dùng so ngưỡng | Giá trị sát biên kiểu, phần lẻ mới, số âm và so theo khóa |
| Đổi kiểu mã từ chuỗi sang số | Mất số 0 đầu, hai mã khác nhau bị gộp | `0010` và `10` nếu nguồn coi khác nhau; join và khóa |
| Thêm/bỏ thành phần khóa | Một sự kiện không còn chỉ tới cùng đơn vị cập nhật | Hai dòng mới cùng khóa cũ; update/delete của từng dòng |
| Đổi join, biểu thức tính hoặc bộ lọc CDS | Có thể đổi hạt/tập dòng dù danh sách cột không đổi | Dòng bị nhân, vào/ra phạm vi, master thay nhưng fact không đổi |
| Đổi amount nguồn hoặc currency reference | Tiền cũ và mới cùng tên nhưng khác căn cứ | Cặp amount–currency, dấu và cầu nối chênh lệch |
| Đổi timestamp/logic cột thay đổi | Bị đọc lặp hoặc bỏ bản cũ cập nhật | Timestamp trùng, độ chính xác đổi, bản ghi cũ thay đổi sau nâng cấp |
| Thêm trường tổ chức hoặc trường dùng quyền | Phạm vi được phép xem có thể thay đổi | Mỗi danh tính đúng/ngoài quyền, export và đường đọc khác được duyệt |

“Thêm cột” không tự đồng nghĩa thay đổi an toàn. Ngược lại, không phải mọi thay đổi đều bắt buộc xóa đích và nạp lại. Kết luận phải dựa trên tuyến, phiên bản và loại thay đổi thực sự được hỗ trợ.

### 2.3. Một cờ CDC không thay thế phân tích phụ thuộc

Tài liệu **Analytics Annotations** mô tả mapping CDC giữa phần tử CDS và khóa bảng nền. Vì vậy, khi cấu trúc hoặc join đổi, kiểm lại ánh xạ khóa và loại thay đổi cần phản ánh, không chỉ tìm annotation vẫn còn `true`. Với nguồn CDS, lưu bằng chứng nguồn có khả năng extraction/CDC đúng bản phát hành và được consumer dự kiến nhìn thấy. [SAP — Analytics Annotations](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/c2dd92fb83784c4a87e16e66abeeacbd.html?version=202110.002), [SAP — CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html).

Các câu hỏi nghiệp vụ vẫn do dự án trả lời: thay đổi phân loại lịch sử có cần cập nhật báo cáo cũ không, hay báo cáo phải giữ cơ cấu tại thời điểm giao dịch? Một cơ chế phát hiện thay đổi hợp lệ không tự quyết định câu hỏi đó.

## 3. Đặt kiểm tra trong đúng tuyến SAP

### 3.1. Không chuyển khả năng của một tuyến sang tuyến khác

Lập hồ sơ tuyến trước khi viện dẫn một tính năng:

```text
Source: hệ, client, edition, release, object/version
Interface: CDS/ODP, SLT, SQL service hoặc giao diện được hỗ trợ khác
Consumer: sản phẩm, connection type, phiên bản và object runtime
Target: kiểu space/object và schema version
Load: Initial Only / Initial and Delta / Delta Only nếu tuyến hỗ trợ
Run: theo interval hoặc scheduled nếu áp dụng
Change: loại schema change thực tế và các dependency
Decision: tiếp tục, kiểm chứng thêm, hoặc cần phương án khởi tạo lại
```

Ví dụ tính năng **Capture Source Schema Changes** trong tài liệu Datasphere hiện hành bị giới hạn theo nguồn SAP ABAP với SLT container và loại đích được nêu. Không coi đây là cam kết cho mọi CDS/ODP hoặc connector mang chữ CDC. Kiểm prerequisites và hỗ trợ của đúng tenant/release. [SAP — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html).

### 3.2. Phân biệt phát hiện, chấp nhận và điền lịch sử

Với schema capture của nguồn **SAP ABAP (SLT)**, thay đổi cần được xem xét trước khi áp dụng; trạng thái pending có thể chỉ xuất hiện khi có dữ liệu mới sau thay đổi. Tài liệu hiện hành nêu đích HANA hoặc Local Table (File), nhưng đích file chỉ hỗ trợ thêm cột nullable không thuộc khóa. Ở đường chỉnh sửa thêm cột thông thường, dữ liệu đã tải có thể bị xóa và object nạp lại. Đây là các nhánh khác nhau, không phải một bảo đảm cho mọi CDS/ODP. [SAP — Modify Replication Flow Object Schemas and Settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a24c71f3ba7548909534d4cb52cefbfc.html).

Ba quyết định của hồ sơ vì thế phải tách riêng:

1. Hệ thống có phát hiện và chấp nhận thay đổi không?
2. Các sự kiện đang chờ được đọc/diễn giải đúng phiên không?
3. Những dòng không phát sinh sự kiện có đủ cột và giá trị mới cho báo cáo không?

Không có cảnh báo chưa chứng minh metadata không đổi. Không còn cảnh báo cũng chưa chứng minh đã điền lịch sử.

### 3.3. Không dùng Restart như nút sửa mọi lỗi

Pause/resume, stop và restart không phải ba cách tương đương. Tài liệu giám sát nêu **Restart Object không được hỗ trợ khi Delta Load Run là At Scheduled Time**; phải xem đúng trạng thái và cách chạy. Không bấm lại để thử vận may, không tự bỏ subscription, xóa hàng đợi hay sửa checkpoint. [SAP — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US).

Trong bài này, việc “tạo thế hệ mới” là mô hình chứng minh của bộ thử. Khi triển khai thật, phải ánh xạ sang quy trình được nguồn và consumer hỗ trợ; không tự tạo một giá trị thời gian rồi gọi đó là điểm tiếp tục hợp lệ.

## 4. Ví dụ hoàn chỉnh: tổng tiền đúng nhưng cấu trúc mới chưa đủ dùng

### 4.1. Hợp đồng dữ liệu V1 và yêu cầu V2

Dự án học tập `SCHEMA-DELTA-01` lấy tập dòng giá trị có dấu của một nguồn được phép đọc, đưa vào bảng hiện trạng rồi báo cáo. Để tập trung vào schema, tất cả dữ liệu đều đã chuẩn hóa cùng EUR; không có thuế, tỷ giá, đổi đơn vị hoặc chuyển múi giờ.

- Hệ nguồn logic S1, client 100, ledger 0L, năm tài chính 2026.
- Khóa V1 gồm hệ nguồn, client, ledger, công ty, năm, số tài liệu và dòng.
- `SignedAmount` là số tiền có dấu. Bộ V1 dùng hai chữ số thập phân.
- V2 vẫn cùng hạt/khóa và căn cứ measure, nhưng yêu cầu giữ chính xác bốn chữ số thập phân của measure chuẩn hóa.
- V2 bổ sung `SalesChannel`, một mã phân loại do nguồn có thẩm quyền cung cấp.
- Nhóm quản trị yêu cầu báo cáo toàn bộ các dòng còn hiện diện theo **kênh tại snapshot đối chiếu**, không chấp nhận để thiếu kênh cho dòng lịch sử trong fixture chuẩn.
- R, W, O là ba kênh giả lập; không có mã nào là SAP standard trong bài.
- Việc xóa thử nghiệm là xóa bản ghi của bộ dữ liệu giả lập để thử semantics, không phải cách xóa bút toán SAP đã hạch toán.

Quy tắc số học trong bài là decimal chính xác; bốn số lẻ dùng dấu chấm trong bảng kỹ thuật. Báo cáo có thể hiển thị hai số lẻ nhưng đối chiếu giữ nguyên bốn. Không suy từ ví dụ rằng mọi kiểu `CURR` trong SAP đều có scale kỹ thuật như nhau.

### 4.2. Snapshot S0 và dữ kiện lịch sử có thẩm quyền

V1 chưa lấy `SalesChannel` về đích, nhưng bộ oracle S0 dưới đây đã có nhãn từ nguồn chuẩn để nghiệm thu V2. Đó không phải giá trị được đoán từ amount hay người dùng tự gán sau lỗi.

| ID | Công ty | Tài liệu/dòng | SignedAmount EUR | SalesChannel chuẩn ở S0 |
|---|---|---|---:|---|
| R01 | 1000 | 71001/10 | 120.0000 | R |
| R02 | 1000 | 71002/10 | 80.0000 | W |
| R03 | 1000 | 71003/10 | -20.0000 | R |
| R04 | 1000 | 71004/10 | 50.0000 | O |
| R05 | 2000 | 72001/10 | 90.0000 | W |
| R06 | 2000 | 72002/10 | 30.0000 | O |
| R07 | 2000 | 72003/10 | 25.0000 | R |
| R08 | 2000 | 72004/10 | -25.0000 | R |

Số kiểm soát S0:

```text
8 dòng vật lý = 8 khóa phân biệt
Dương: 395.0000 EUR
Âm:    -45.0000 EUR
Thuần: 350.0000 EUR
Công ty 1000: 230.0000; công ty 2000: 120.0000
Kênh R: 100.0000; W: 170.0000; O: 80.0000
```

R07/R08 triệt tiêu số tiền nhưng vẫn là hai dòng cần giữ. Không bỏ chúng để làm phép so tổng đơn giản hơn.

### 4.3. Nhật ký sau thay đổi metadata

Ở bộ thử này, G1 đã hoàn tất S0. G2 là thế hệ hợp đồng V2 được kiểm chứng riêng. Các vị trí `B0` và `B1` là ký hiệu ranh giới của fixture, không phải timestamp hoặc số request SAP thật.

Từ S0 đến S1 chỉ có các thao tác logic sau:

| Sự kiện | ID | Thay đổi có thẩm quyền | Trạng thái cuối cần có |
|---|---|---|---|
| E01 | R02 | Amount 80.0000 → 80.1250; kênh W | Một R02: 80.1250/W |
| E02 | R04 | Xóa khỏi bộ dữ liệu thử | Không còn R04 trong hiện trạng |
| E03 | R06 | Chỉ đổi kênh O → R; tiền vẫn 30.0000 | Một R06: 30.0000/R |
| E04 | R09 | Thêm công ty 1000, tài liệu 71005/10, +40.3750/W | Một R09 đúng khóa |
| E05 | R10 | Thêm công ty 2000, tài liệu 72005/10, -10.5000/O | Một R10 có dấu âm |

Các ID R01/R03/R05/R07/R08 **không được gửi lại** trong nhật ký này. Đây là dữ kiện của fixture; không khẳng định mọi sản phẩm sẽ hành xử như vậy sau mọi kiểu schema change. Nó được chọn để làm lộ một lỗ hổng kiểm chứng lịch sử.

Không coi E03 là không quan trọng chỉ vì delta tiền bằng 0. Không coi E05 là delete vì amount âm. E02 là thao tác xóa logic đã chuẩn hóa, không có amount để cộng.

### 4.4. Tính S1 trước khi nhìn kết quả đích

```text
350.0000
+  0.1250  do R02 đổi amount
- 50.0000  do R04 không còn
+  0.0000  do R06 chỉ đổi kênh
+ 40.3750  do R09 mới
- 10.5000  do R10 mới
=330.0000 EUR
```

S1 phải có chín khóa: R01/R02/R03/R05/R06/R07/R08/R09/R10.

| Kiểm soát S1 | Kết quả chuẩn |
|---|---:|
| Dòng vật lý / khóa phân biệt | 9 / 9 |
| Tổng dương / tổng âm | 385.5000 / -55.5000 EUR |
| Tổng thuần | 330.0000 EUR |
| Công ty 1000 / 2000 | 220.5000 / 109.5000 EUR |
| Kênh R / W / O | 130.0000 / 210.5000 / -10.5000 EUR |
| SalesChannel thiếu | 0 dòng |

Tổng theo công ty và theo kênh đều cộng về 330, nhưng chúng không thay thế kiểm amount và nhãn từng khóa. Cần xác nhận R06 từ O sang R, không chỉ thay một số trên bảng tổng.

### 4.5. Ca A: tiếp nhận cột mới nhưng bỏ qua lịch sử

Đích V1 ban đầu chỉ có amount. Một ứng viên thay đổi thêm `SalesChannel` trống cho toàn bộ dòng cũ, rồi áp E01–E05 chính xác. Do chỉ bốn dòng cuối hiện diện nhận after-image V2, kết quả là:

| Nhóm của ứng viên | Các ID | Tổng EUR |
|---|---|---:|
| R | R06 | 30.0000 |
| W | R02, R09 | 120.5000 |
| O | R10 | -10.5000 |
| Thiếu kênh | R01, R03, R05, R07, R08 | 190.0000 |
| Tổng | Chín khóa | 330.0000 |

Ứng viên đạt tổng tiền, số dòng và khóa nhưng **trượt hợp đồng báo cáo V2**: năm dòng thiếu kênh. Nhóm thiếu bằng 190 không có nghĩa chỉ thiếu một dòng. Trong đó có cặp +25/-25 vẫn phải được điền đúng.

Cách xử lý của thiết kế phải bảo toàn tất cả dòng và amount, lấy kênh lịch sử theo snapshot có thẩm quyền, rồi chứng minh cách tiếp tục delta không ghi đè lại bằng bản ảnh cũ. Không gán tất cả null thành R để làm qua cổng chất lượng. Không đưa R07/R08 ra ngoài báo cáo vì net bằng 0.

Nếu yêu cầu khác cho phép lịch sử “chưa biết kênh”, cần một hợp đồng V2 khác, nhãn và quyết định nghiệp vụ riêng. Không lén sửa tiêu chí trong khi nghiệm thu phiên đang yêu cầu đủ kênh.

### 4.6. Ca B: schema nhận bốn số lẻ nhưng đích vẫn ép hai số lẻ

Ca này độc lập với ca A, bắt đầu từ S1 chuẩn đủ kênh. Giả sử phép ép của ứng viên làm tròn từng dòng theo quy tắc half-away-from-zero về hai số lẻ:

```text
R02: 80.1250  → 80.1300, delta +0.0050
R09: 40.3750  → 40.3800, delta +0.0050
Các dòng khác giữ nguyên trong fixture
Tổng sai: 330.0100 EUR
```

Nếu ứng viên cắt bỏ phần lẻ thay vì làm tròn, R02=80.1200 và R09=40.3700, tổng thành 329.9900. Đây là hai ca khác nhau; không cộng delta của chúng.

Chỉ thay định dạng hiển thị không sửa dữ liệu đã mất. Cần xác minh kiểu thực của cột đích, mapping, phép cast và precision/scale xuyên suốt mô hình. Đối chiếu trên giá trị số gốc, không so chuỗi “330” đã rút gọn.

### 4.7. Ca C: thay đổi khóa là thay đổi hạt

Ca độc lập C bắt đầu từ S1 chuẩn. Một phiên nguồn mới chia R01 thành hai dòng có `SplitNo`: 01 mang 70.0000, 02 mang 50.0000; các dòng khác mang 00. Khóa mới thêm `SplitNo`; số tiền và câu hỏi báo cáo tổng không đổi.

- Đúng: mười dòng/mười khóa mới, tổng 330.0000, hai dòng thay R01 cộng 120.
- Nếu consumer vẫn dùng khóa cũ và thứ tự thử cho bản 50 ghi đè bản 70: còn chín dòng, tổng 260.0000.
- Nếu còn giữ nguyên R01/00=120 rồi thêm hai bản chia: mười một dòng, tổng 450.0000.

Không phải cứ thêm `SplitNo` vào khóa đích là đủ. Cần xác định cách nguồn mới biểu diễn việc kết thúc khóa cũ, hạt mới, lịch sử, sự kiện tồn đọng và điểm nối. Bản schema/khóa V1 và V3 cần một kế hoạch chuyển đổi được kiểm chứng riêng. Không lấy baseline cũ rồi tiếp tục một cách suy đoán chỉ vì tên source object không đổi.

### 4.8. Thiết kế chuyển đổi của hồ sơ mẫu

Thiết kế đề xuất cho bộ thử V1→V2 là một ứng viên tách biệt, không phá phiên đang công bố:

```mermaid
flowchart TD
    A["Chốt contract V1 và phiên đã công bố"] --> B["So metadata nguồn consumer và đích"]
    B --> C{"Tuyến hỗ trợ loại thay đổi này?"}
    C -->|Chưa chứng minh| D["HOLD và chọn quy trình được hỗ trợ"]
    C -->|Có bằng chứng| E["Chuẩn bị ứng viên V2 và baseline nhất quán"]
    E --> F["Kiểm lịch sử cột mới cùng khóa và scale"]
    F --> G["Áp chuỗi thay đổi tới B1"]
    G --> H["So dòng khóa tiền nhóm và quyền"]
    H --> I{"Đủ bằng chứng?"}
    I -->|Chưa| J["Giữ phiên cũ có nhãn và sửa ứng viên"]
    J --> F
    I -->|Đủ| K["Phê duyệt đổi điểm công bố"]
    K --> L["Thử replay và theo dõi thay đổi sau B1"]
```

Bốn quyết định có lý do:

1. **Giữ phiên công bố V1 và tạo ứng viên riêng.** Người dùng không thấy một bảng đang rỗng hoặc đang điền dở. Nếu cơ chế sản phẩm không hỗ trợ giữ hai đường như thiết kế, phải có phương án gián đoạn được phê duyệt; không khẳng định có tính năng atomic switch mặc định.
2. **Cùng baseline và cùng biên khi so.** Không lấy ảnh V2 đang thay đổi lúc 10:10 so với V1 ở 10:00 rồi gọi mọi chênh lệch là lỗi schema. Fixture có oracle B0/B1; môi trường thật phải cung cấp bằng chứng ranh giới tương ứng.
3. **Giữ amount và currency, so phần lẻ theo khóa.** Tổng có thể tình cờ triệt tiêu sai lệch hoặc bị định dạng che mất. Một cột đủ rộng về ký tự chưa chứng minh decimal giữ nguyên.
4. **Tách điền lịch sử khỏi bắt kịp thay đổi.** Việc một dòng được gửi lại trong delta không bảo đảm mọi dòng đã có kênh. Nghiệm thu hai phần riêng rồi kiểm chung trạng thái cuối.

Nếu dùng initial lại, oracle G2/B0 là tám dòng V2 đã đủ kênh, tổng 350.0000. Catch-up E01–E05 đưa ứng viên tới chín dòng/330.0000. Không append G1/S0 và G2/S1 thành một tập báo cáo: phép cộng đó cho 17 dòng vật lý, 10 khóa cũ phân biệt và 680.0000 EUR. Generation dùng để phân biệt lịch sử kỹ thuật, không làm hai ảnh của cùng giao dịch trở thành hai giao dịch hợp lệ.

## 5. Quy trình kiểm chứng trước, trong và sau thay đổi

### 5.1. Trước cửa sổ triển khai

- Ghi contract/schema/mapping hiện tại cùng các phụ thuộc tới report, export và quyền.
- Lưu số kiểm soát và tập khóa của phiên đã công bố bằng danh tính được phép.
- Xác minh có bằng chứng nguồn–consumer–đích hỗ trợ thay đổi hoặc quy trình khởi tạo lại dự định.
- Đo thời gian nạp ban đầu/catch-up trong điều kiện thử; không hứa một cửa sổ ngừng chỉ từ số dòng.
- Xác định dữ liệu đang chờ có schema nào, điểm đã nhận và điểm đã áp dụng bền vững.
- Chốt điều kiện dừng và người có thẩm quyền cho phép thay đổi/công bố.

Nhật ký chỉ giữ định danh và bằng chứng cần thiết; không nhúng mật khẩu, token hoặc snapshot rộng quyền vào một vé hỗ trợ có nhiều người xem.

### 5.2. Khi nguồn đã đổi

Đọc lại metadata qua đúng connection. Lần lượt đối chiếu schema source, schema consumer và target. Kiểm sự kiện đầu tiên sau thay đổi và một dòng lịch sử không thay đổi. Đừng chỉ xem bản ghi mới nhất vì nó thường tình cờ có đủ cột mới.

Các cổng dữ liệu cần độc lập với trạng thái job:

```text
Metadata không đúng phiên       → không công bố ứng viên
Thiếu cột cần thiết              → không tự lấp giá trị nghiệp vụ
Có lỗi decimal/khóa              → dừng chứng nhận dữ liệu
Lịch sử thiếu kênh bắt buộc       → chưa đạt hợp đồng phân nhóm
Điểm nhận mới hơn điểm applied   → chưa khẳng định bắt kịp
Đúng tổng nhưng lệch khóa/field   → FAIL dữ liệu
Không có bằng chứng quyền thật  → NOT_TESTED phần runtime
```

### 5.3. Sau khi nạp/catch-up

Đối chiếu cả một sự kiện mới sau B1 để chứng minh luồng không chỉ đúng tại ảnh thử. Chạy lại cùng tập sự kiện của fixture trên bảng hiện trạng phải giữ chín khóa và 330.0000, không nhân dòng. Kiểm export, bộ lọc và nhóm, không chỉ tile tổng.

Tài liệu nguồn ABAP của Datasphere có các quy tắc kiểu dữ liệu/content type và điều kiện khóa theo từng loại nguồn. Phải so schema thực, không suy độ chính xác chỉ từ độ dài hiển thị của cột nguồn. [SAP — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html?locale=en-US&version=LATEST).

### 5.4. Hồ sơ nghiệm thu đã điền của fixture

Các quan sát dưới đây là giả lập để hướng dẫn cách kết luận, không thay cho log SAP runtime.

| Cổng | Điều kiện và thao tác | Quan sát mẫu cần đối chiếu | Quyết định |
|---|---|---|---|
| G1 — phạm vi | Chọn đúng source/interface/target và schema V2 | Chưa có hồ sơ release/runtime của môi trường thật | NOT_TESTED hỗ trợ thật; chưa cho production |
| G2 — baseline V2 | Đọc oracle G2/B0 có đủ lịch sử | 8 khóa, 350.0000, R100/W170/O80, 0 thiếu kênh | PASS phép tính fixture |
| G3 — catch-up | Áp E01–E05 tới B1 | 9 khóa, 330.0000, R130/W210.5/O-10.5 | PASS nếu cả field theo khóa đúng |
| G4-bad — lịch sử | Ứng viên thêm cột trống, chỉ áp delta | 9 khóa/330 nhưng 5 dòng thiếu kênh, tổng thiếu 190 | FAIL hợp đồng V2, không ký vì total khớp |
| G4-R — retest | Điền từ baseline có thẩm quyền và bắt kịp cùng B1 theo thiết kế được thử | Đủ R01/R03/R05/R07/R08 đúng nhãn; 0 thiếu; các số G3 giữ nguyên | PASS sửa fixture; phải kiểm continuity thật riêng |
| G5 — decimal | Đối chiếu raw bốn số lẻ | R02=80.1250, R09=40.3750, R10=-10.5000 | PASS precision của kết quả thử, không dùng tolerance 0.01 để bỏ lỗi |
| G5-bad — lỗi độc lập | S1 đủ kênh nhưng cast từng dòng theo ca B làm tròn hai số lẻ | R02=80.1300, R09=40.3800; 9 khóa/330.0100, dù chart có thể hiện 330.01 hoặc 330 | FAIL contract V2; giữ diff kiểu và hai delta +0.0050, chưa công bố ứng viên |
| G5-R — retest nối G5-bad | Sửa kiểu/cast ở tầng làm mất scale, dựng lại ứng viên từ dữ liệu bốn số lẻ có thẩm quyền rồi catch-up tới cùng B1 | R02=80.1250, R09=40.3750; 9 khóa/330.0000, dương385.5000/âm-55.5000; nhóm R130/W210.5/O-10.5 | PASS sửa fixture; không chỉ mở rộng cột đã mất phần lẻ hoặc đổi format chart |
| G6 — replay | Đọc lại E01–E05 theo semantics hiện trạng đã chọn | Vẫn 9 dòng/9 khóa, cùng giá trị từng khóa/330 | PASS phạm vi replay đã thử |
| G6-old — ảnh cũ độc lập | S1 V2 đã đúng; một lần giao sau đó mang R02 của V1 với amount80.0000 và không có kênh | Chưa có bằng chứng thứ tự/phiên có thẩm quyền cho phép áp bản này | HOLD bản tin và chặn chứng nhận ứng viên bị ảnh hưởng; không gọi nó là update mới chỉ vì đến sau |
| G7 — quyền | U1000 chỉ công ty 1000, U2000 chỉ 2000, UALL cả hai, U0 không được đọc | U1000: 4 khóa/220.5; U2000: 5 khóa/109.5; UALL: 9/330; U0 bị từ chối | PASS oracle; runtime/export còn cần bằng chứng thật |

Nhánh ngoại lệ G4-bad cho thấy không được “sửa” bằng cách đổi null thành một kênh mặc định. Nhánh lỗi G5 có 330.0100 phải quay lại mapping/kiểu, không tạo dòng bù -0.0100 vào dữ liệu nguồn.

Các retest là quan sát **giả lập**, mỗi ca bắt đầu lại từ baseline đã ghi; không cộng G5-bad vào G6-old. Với G6-old, chỉ được tiếp tục khi cơ chế của tuyến thật đã chứng minh cách nhận diện và xử lý bản ảnh cũ, hoặc dựng lại ứng viên từ baseline/chuỗi được hỗ trợ. Đầu ra cần kiểm lại là R02=80.1250/W, đủ chín khóa và toàn bộ số kiểm soát S1; không suy thứ tự từ số generation hay giờ nhận. Chưa có chứng cứ ấy thì giữ HOLD, không sửa tay amount để tạo một kết quả PASS.

Phiếu `SCHEMA-DELTA-01/V2-B1` bàn giao: diff metadata, contract V2, baseline S0, nhật ký E01–E05, oracle S1, quan sát G4-bad/G4-R, bảng delta theo khóa, kiểm quyền và giới hạn chưa thử. Người phụ trách nguồn xác nhận định nghĩa/schema; người phát triển xác nhận mapping và khả năng cập nhật; người kiểm thử xác nhận số/khóa; người phụ trách báo cáo ký phạm vi ngữ nghĩa và thời điểm công bố. Đây là vai trò trong tình huống, không phải role SAP standard.

Không ký rằng mọi schema change tương lai đều tương thích. Kết luận tối đa của fixture này là V1→V2 với các loại thay đổi, tập khóa và chuỗi sự kiện đã nêu có bộ oracle nhất quán. Cần bằng chứng hỗ trợ, tính liên tục, quyền và hiệu năng trên hệ thống thật trước khi đổi điểm công bố thật.

### 5.5. Khi phải quay lại hoặc dựng lại ứng viên

Nếu ứng viên hỏng, giữ quan sát cũ và chỉ đưa người dùng về phiên hợp lệ đã được giữ theo kế hoạch. “Quay lại” không có nghĩa giả vờ nguồn chưa đổi. Phiên V1 không chứa kênh mới và có biên cũ; phải ghi rõ độ cũ và giới hạn đó.

Nếu không thể chứng minh đọc lại đầy đủ thay đổi, giữ trạng thái HOLD, chọn quy trình khởi tạo lại được hỗ trợ và đối chiếu baseline mới. Không tự tăng checkpoint đến giờ hiện tại. Không xóa log nguồn hoặc subscription chỉ để hết cảnh báo.

Đặc biệt, đổi schema quay về phiên cũ có thể không hoàn tác được dữ liệu bị cắt mất, khóa bị gộp hoặc target bị xóa. Chỉ một bản cấu hình cũ không đủ phục hồi lịch sử. Năng lực phục hồi phải được kiểm trước triển khai, không đợi mất dữ liệu mới tìm.

## 6. Bộ ca kiểm thử độc lập

Mỗi ca bắt đầu từ baseline được ghi; không cộng kết quả các ca lỗi để suy một tổng lỗi chung. Các mã T là nhãn kiểm thử của bài.

| Ca | Đầu vào/thay đổi duy nhất | Kết quả kỳ vọng hoặc điều kiện chặn |
|---|---|---|
| T01 | S0 V1 chuẩn | 8 khóa/350, 395/-45; lưu phiên công bố |
| T02 | G2/B0 V2 đã đủ lịch sử | 8 khóa/350, R100/W170/O80, 0 thiếu |
| T03 | T02 rồi E01–E05 | 9 khóa/330, công ty 220.5/109.5; field theo khóa đúng |
| T04 | Ca A: cột mới trống trên dữ liệu cũ | 5 dòng thiếu/190 EUR; FAIL V2 dù total330 |
| T05 | S1 chuẩn, ép half-away từng dòng hai số lẻ | 330.0100; phát hiện R02/R09 mỗi dòng +0.0050 |
| T06 | S1 chuẩn, cắt hai số lẻ | 329.9900; độc lập T05 |
| T07 | S1 chuẩn, bỏ E03 đổi kênh | Total330 nhưng R100/W210.5/O19.5; FAIL thuộc tính |
| T08 | S1 chuẩn, còn R04=50 vì bỏ delete | 10 khóa/380; không coi R04 là dòng nghiệp vụ mới |
| T09 | S1 chuẩn nhưng loại R10 âm | 8 khóa/340.5; FAIL dấu/tập dòng |
| T10 | S1 chuẩn, mất R07/R08 | 7 khóa/330; dương360.5/âm-30.5; FAIL đủ dòng |
| T11 | Append nguyên S0 và S1 | 17 dòng, 10 khóa cũ phân biệt, 680; FAIL trộn thế hệ |
| T12 | S1 chuẩn, replay đúng hiện trạng | Vẫn 9/330, không đổi amount/kênh theo khóa |
| T13 | Khóa V3 chia R01 thành70/50 | Đúng10 khóa mới/330; khóa cũ giữ bản50 thành9/260 |
| T14 | V3 nhưng giữ cả R01/00 cũ và hai bản chia | 11 dòng/450; FAIL kết thúc khóa cũ |
| T15 | S1 chuẩn, U1000 đọc/export | Chỉ4 khóa công ty1000/220.5, không có tổng nhóm toàn hai công ty |
| T16 | Metadata nguồn đổi nhưng chưa có sự kiện mới | Chưa coi trạng thái không đổi là bằng chứng schema không đổi; so metadata và chạy ca được duyệt |
| T17 | S1 chuẩn, nhận bản ảnh cũ V1 sau bản V2 | Phải xử lý theo contract version/order đã chứng minh, không làm mất channel/scale; nếu chưa phân biệt được thì chặn |
| T18 | Không có bằng chứng điểm nối khi dựng lại | HOLD dù snapshot một lần có9/330; chưa chứng minh không hở đoạn |

T17 không quy định một thuật toán version chung cho SAP. Dự án phải chứng minh cơ chế thực tế của tuyến; bộ thử chỉ nêu bất biến cần giữ và hành vi khi thiếu căn cứ.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Chỉ so tên cột | Bỏ sót khóa, scale, nullability và semantics | So metadata ba lớp, ghi mapping version và trường ảnh hưởng |
| Coi thêm nullable luôn an toàn | Lịch sử thiếu kênh nhưng báo cáo vẫn được ký | Chọn một dòng không đổi và kiểm count thiếu theo khóa |
| Cho rằng schema capture áp dụng mọi nguồn | Dùng thủ tục không được hỗ trợ cho CDS/ODP khác tuyến | Xác minh source/interface/consumer/target và release trước |
| Job không đỏ nên kết luận không có thay đổi | Schema chưa được phát hiện hoặc chưa có sự kiện | So metadata chủ động và ca đầu sau thay đổi theo tài liệu |
| Chỉ thử insert mới | Không thấy lỗi lịch sử, update cũ, delete hoặc đổi nhóm | Thử đủ E01–E05 và một dòng không có sự kiện |
| Nới dung sai tiền để bỏ mất phần lẻ | Làm sai measure V2 | Giữ bốn số lẻ và so delta từng khóa, sửa cast/cột đích |
| Đổi null thành R | Có vẻ đủ dữ liệu nhưng phân loại sai | Dùng nguồn nhãn có thẩm quyền hoặc chặn hợp đồng yêu cầu đầy đủ |
| Chỉ thêm cột khóa mới ở đích | Không kết thúc bản khóa cũ, hoặc mất một phần chia | Thiết kế migration hạt và kiểm update/delete theo khóa mới |
| Append baseline mới vào ảnh cũ | Ảnh của cùng giao dịch bị cộng hai lần | Tách generation/hiện trạng và kiểm tập khóa sau công bố |
| Tự đặt checkpoint bằng giờ deploy | Hở hoặc chồng đoạn thay đổi | Giữ bằng chứng baseline/received/applied của cơ chế được hỗ trợ |
| Dùng tài khoản quản trị ký quyền | Không thấy phạm vi bị mở rộng | Thử người dùng thực, export và các đường đọc được phép kiểm |
| Chỉ giữ cấu hình rollback | Không lấy lại dữ liệu đã bị cắt/xóa | Thử phục hồi với snapshot/lịch sử đủ trước cửa sổ thay đổi |
| Xóa log/subscription để hết lỗi | Mất khả năng tái dựng ranh giới | Bảo toàn bằng chứng, dùng quy trình phục hồi được hỗ trợ |
| Tuyên bố PASS production từ fixture | Bỏ trống hỗ trợ, continuity và hiệu năng thật | Tách PASS phép tính, NOT_TESTED runtime và người chịu trách nhiệm |

## Bài thực hành

Các bài độc lập, dùng EUR và quy tắc fixture đã cho. Không cần tài khoản SAP để tính oracle; kiểm tra hệ thống thật là một bước khác có quyền và quy trình riêng.

### Bài 1 — Tổng đúng nhưng cột mới chưa đủ

Dùng kết quả ca A: R06=30/R, R02=80.125/W, R09=40.375/W, R10=-10.5/O; R01/R03/R05/R07/R08 thiếu kênh và còn amount như S0.

1. Tính tổng toàn bộ, tổng thiếu kênh và số dòng thiếu.
2. Vì sao cùng chín khóa và 330 không đủ nghiệm thu V2?
3. Viết một điều kiện Given–When–Then cho retest lịch sử mà không thêm giao dịch mới.

### Bài 2 — Scale đổi và sai lệch nhỏ

Dùng S1 chuẩn. Ứng viên A làm tròn từng dòng half-away-from-zero về hai số lẻ. Ứng viên B cắt bỏ phần lẻ sau hai số. R02=80.1250, R09=40.3750, R10=-10.5000; các dòng khác là bội số 0.01.

Tính tổng mỗi ứng viên và delta so với330.0000. Chỉ đổi số chữ số hiển thị trên chart có sửa lỗi không? Giải thích cần kiểm lớp nào.

### Bài 3 — Khóa mới không chỉ là một cột mới

V3 chia R01=120 thành hai khóa SplitNo01=70 và02=50; tám dòng còn lại mang00. Một consumer vẫn dùng khóa cũ, bản50 được áp sau bản70. Một consumer khác giữ R01/00=120 rồi thêm hai bản chia.

Tính count và total của từng consumer, so với kết quả đúng. Nêu thông tin phải làm rõ trước khi tái dùng điểm delta cũ.

### Bài 4 — Số khớp và count có thể đánh lừa

Đích X ở S1 thiếu R07/R08 nhưng các dòng khác đúng. Đích Y đủ chín khóa và amount đúng, nhưng R06 vẫn ở O thay vì R. Tính số kiểm soát bị lệch của X và bảng kênh của Y. Mỗi đích cần một loại bằng chứng sửa nào?

### Bài 5 — Nạp lại và điểm công bố

Đích đang công bố S0/G1,8 khóa/350. Ứng viên G2 đã có S1,9 khóa/330. Một người đề nghị nối hai tập vì đã có cột Generation nên “không trùng khóa”. Người khác đề nghị dùng Delta Only bắt đầu ở thời điểm deploy để tránh tải lịch sử.

Đánh giá hai đề nghị đối với yêu cầu bảng hiện trạng đầy đủ và kênh lịch sử. Viết bộ bằng chứng tối thiểu để chuyển điểm công bố từ G1 sang G2.

### Bài 6 — Quyền và kết luận có phạm vi

U1000 chỉ được công ty1000. U2000 chỉ được2000. UALL được cả hai. Tất cả dùng cùng S1 đã đủ V2. Hồ sơ hiện mới chứng minh tính toán fixture, chưa có metadata/runtime thật của tuyến; màn hình job của một tài khoản quản trị là xanh.

Tính count/amount kỳ vọng từng người. Có được ký quyền/runtime hoặc mọi schema change tương lai không? Viết kết luận bàn giao ngắn, phân biệt phần đã kiểm và phần đang chặn.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án các bài thực hành</summary>

**Bài 1.** Tổng có kênh là30+120.5-10.5=140; phần thiếu120-20+90+25-25=190; tổng330 và năm dòng thiếu. V2 yêu cầu phân nhóm đầy đủ theo kênh snapshot, nên FAIL dù tiền/count/khóa đúng. GWT mẫu: Given cùng nguồn nhãn và biênB1, When điền lịch sử theo thiết kế được hỗ trợ rồi bắt kịp tớiB1, Then vẫn chín khóa/330, không phát sinh tiền mới, R01/R03/R07/R08 ởR vàR05 ởW, toàn bộ nhóm R130/W210.5/O-10.5, không null; giữ kết quả ca lỗi trước sửa.

**Bài 2.** A: R02=80.13 vàR09=40.38, tăng0.005 mỗi dòng, tổng330.01, delta+0.01. B:80.12 và40.37, giảm0.005 mỗi dòng, tổng329.99, delta-0.01. Chỉ định dạng không khôi phục chữ số đã mất; kiểm kiểu đích, cast/mapping, metadata consumer và số gốc từng khóa. Không dùng tolerance0.01 để chấp nhận hai phép hiện thực sai contract.

**Bài 3.** Đúng mười khóa/330. Consumer khóa cũ ghi đè70 bởi50 làm mất70: chín dòng/260. Consumer giữ bản120 và thêm70/50 có mười một dòng/450. Cần chứng minh hạt mới, khả năng nguồn/consumer, cách kết thúc khóa cũ, baseline và sự kiện đang chờ thuộc phiên nào, cơ chế tiếp tục/khởi tạo lại, lịch sử và quyền. Không so vị trí hai generation bằng giá trị số đơn thuần.

**Bài 4.** X còn bảy khóa, total330 nhưng dương385.5-25=360.5, âm-55.5+25=-30.5; thiếu hai khóa và lịch sử hợp lệ. Sửa nguyên nhân mất cặp, retest đủ chín khóa. Y giữ330 nhưng R100/W210.5/O19.5; phải chứng minh sự kiện đổi thuộc tính E03 tới đích và nhómR/O được cập nhật đúng, không tạo amount để bù. Với Y, count, khóa và tổng dương/âm đều có thể khớp; cần so field và nhóm.

**Bài 5.** Nối ảnh cho17 dòng vật lý,10 khóa cũ phân biệt và680; Generation không tạo thêm doanh thu. Delta Only sau deploy không tự có những dòng lịch sử không thay đổi và không tự chứng minh điểm nối; không phù hợp chỉ bằng đề nghị đó. Bộ chứng minh: contract/schema/mappingV2, baseline nhất quán đã đủ kênh, chuỗi tớiB1, nhận/applied/durable tương ứng, oracle chín khóa/330/công ty/nhóm/field, replay, quyền/export, phụ thuộc report và kế hoạch quay về phiên hợp lệ. Chỉ đổi công bố sau phê duyệt và bằng chứng thật; giữG1 như phiên cũ có nhãn, không cộngG1 vàoG2.

**Bài 6.** U1000 bốn khóaR01/R02/R03/R09,220.5; U2000 năm khóaR05/R06/R07/R08/R10,109.5; UALL chín/330. Không dùng UALL/admin để ký thay quyền của hai người còn lại. Kết luận mẫu: “PASS tính toán và thiết kế bộ thử V1→V2 trên fixtureSCHEMA-DELTA-01 tớiB1. Hỗ trợ tuyến/release, continuity, quyền và hiệu năng SAP runtime vẫnNOT_TESTED; chưa đổi công bố production. Chủ nguồn và người triển khai cần bổ sung bằng chứng ba lớp metadata, lần chạy/điểm nối, retest và thử quyền trước khi người có thẩm quyền ký phạm vi này.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thêm một cột nullable vẫn có thể làm báo cáo sai?
2. Capture Source Schema Changes có chứng minh mọi nguồn CDS/ODP đều tiếp tục không cần khởi tạo lại không?
3. Tại sao thay join hoặc công thức tính cần kiểm dù danh sách cột không đổi?
4. Hai vị trí delta của hai generation có được so lớn/nhỏ như số thường không?
5. Những kiểm soát nào bắt được mất cặp+25/-25 trong S1?
6. “Quay về cấu hình cũ” có tự phục hồi dữ liệu bị cắt scale hoặc xóa đích không?
7. Một bản snapshot chín khóa/330 đã chứng minh continuity sau thay đổi chưa?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Lịch sử không được gửi lại có thể thiếu giá trị bắt buộc về mặt nghiệp vụ; tổng tiền vẫn đúng nhưng phân nhóm sai.
2. Không. Tính năng bị giới hạn theo tuyến/loại nguồn–đích và prerequisites trong tài liệu; phải kiểm đúng môi trường và loại thay đổi.
3. Hạt, tập dòng, phân loại hoặc amount có thể đổi, ảnh hưởng cả dữ liệu cũ và các thay đổi phụ thuộc.
4. Không mặc định. Cần định danh generation, semantics vị trí và bằng chứng nối; giá trị nhỏ trong generation mới không nhất thiết là sự kiện cũ.
5. Tập khóa, count chín, tổng dương385.5 và âm-55.5; net330 riêng lẻ không phát hiện. Field-level comparison còn cần cho lỗi thuộc tính.
6. Không. Cần dữ liệu/lịch sử đủ tái tạo và quy trình phục hồi được thử; cấu hình không tạo lại chữ số đã mất.
7. Chưa. Nó chỉ chứng minh một trạng thái phù hợp nếu oracle đúng; cần bằng chứng baseline–delta, sự kiện tồn đọng và thay đổi sau biên, replay cùng quyền/runtime.

</details>

## Checklist nghiệm thu thay đổi cấu trúc nguồn

- [ ] Ghi đúng edition/release, source object, interface, consumer, target và load mode.
- [ ] Diff metadata nguồn, consumer và đích, gồm key, type, scale, nullability và semantics.
- [ ] Kiểm các trường đổi tên/bỏ đi và phụ thuộc filter, join, quyền, report/export.
- [ ] Có bằng chứng tuyến hỗ trợ loại thay đổi hoặc quy trình khởi tạo lại dự định.
- [ ] Không áp tính năng schema capture của SLT cho nguồn khác theo suy đoán.
- [ ] Chốt ngữ nghĩa điền lịch sử; thử ít nhất một dòng không đổi.
- [ ] Giữ đúng amount–currency và chữ số gốc, không dùng hiển thị để so số.
- [ ] Thử update cũ, insert, delete giả lập và đổi thuộc tính không đổi tiền.
- [ ] Nếu khóa/hạt đổi, có kế hoạch kết thúc khóa cũ và dựng lịch sử mới.
- [ ] Lưu baseline, vị trí đã nhận, đã áp dụng bền vững và biên công bố.
- [ ] So count vật lý, distinct, tập khóa, tiền theo khóa, dương/âm, nhóm và null.
- [ ] Replay không nhân dòng hoặc đưa schema cũ đè dữ liệu mới.
- [ ] Kiểm đúng danh tính cùng export và các đường đọc nằm trong phạm vi được duyệt.
- [ ] Giữ quan sát thất bại, retest, mapping version và trách nhiệm xử lý.
- [ ] Có phương án giữ phiên hợp lệ/gián đoạn được duyệt và năng lực phục hồi thực tế.
- [ ] Tách PASS fixture khỏi hỗ trợ, continuity, quyền, hiệu năng runtime chưa thử.
- [ ] Chỉ công bố phiên mới trong phạm vi có bằng chứng và người có thẩm quyền ký.

## Tài liệu tham khảo

Số liệu, bộ oracle, contract và các thủ tục quyết định của bài là thiết kế học tập riêng. Tài liệu dưới đây được dùng để kiểm tra khả năng sản phẩm và giới hạn liên quan; phải chọn đúng phiên bản của hệ thống triển khai, không coi đường dẫn hiện hành là bằng chứng tenant đã có tính năng.

1. [SAP Help — Modify Replication Flow Object Schemas and Settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a24c71f3ba7548909534d4cb52cefbfc.html): phân biệt chỉnh object/schema thông thường với xử lý thay đổi nguồn được hỗ trợ.
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): load mode, delta run và phạm vi Capture Source Schema Changes.
3. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US): trạng thái, pause/resume và giới hạn thao tác restart.
4. [SAP Help — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html?locale=en-US&version=LATEST): kiểu nguồn, mapping/content type và điều kiện khóa.
5. [SAP Help — Analytics Annotations, ABAP Platform 2021](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/c2dd92fb83784c4a87e16e66abeeacbd.html?version=202110.002): khai báo và ánh xạ khóa CDC; đối chiếu phiên bản thực trước khi dùng.
6. [SAP Help — CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html): kiểm kê khả năng extraction và CDC của view.
7. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): ma trận hỗ trợ theo nguồn–đích–chế độ, không suy từ tên connector.
