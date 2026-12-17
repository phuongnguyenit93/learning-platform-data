# Xác minh điều kiện CDC của CDS trước khi cam kết cập nhật

> **Trọng tâm bài học:** xác minh điều kiện CDC của đúng CDS, phiên bản nguồn, tuyến tích hợp và loại thay đổi trước khi cam kết cập nhật báo cáo. **Nguyên tắc cốt lõi:** chỉ chứng nhận phạm vi đã được đối chiếu bằng khóa, trạng thái, thuộc tính, quyền và mốc dữ liệu; một ảnh preview, annotation hoặc job “Success” không thay thế bộ bằng chứng ấy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt extraction-enabled, generic delta và CDC của CDS trên một tuyến tích hợp xác định.
2. Đọc cấu trúc nguồn và lập bảng ánh xạ khóa để đánh giá automatic CDC hoặc mapping tường minh.
3. Thiết kế phép thử thay đổi bảng chính, bảng nối, trạng thái và dữ liệu bị loại khỏi phạm vi.
4. Đối chiếu tập khóa, số tiền, thuộc tính và quyền, kể cả khi hai tổng tiền giống nhau.
5. Viết kết luận cập nhật có điều kiện, biết lúc nào cần giữ HOLD thay vì hứa “gần thời gian thực”.

## 1. Chốt điều đang được cam kết

### 1.1. CDC không phải tên gọi chung của mọi tải tăng dần

Trong bài, CDC là cơ chế ghi nhận thay đổi gắn với nguồn đã được xác minh; delta là tập hoặc quá trình xử lý phần thay đổi. Không phải cứ có cột `LastChangedAt` rồi lọc lớn hơn lần chạy trước là đã có cùng bảo đảm với CDC.

Tài liệu [Analytics Annotations của ABAP](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/c2dd92fb83784c4a87e16e66abeeacbd.html) phân biệt nhánh `delta.byElement` với `delta.changeDataCapture`. Với CDC được mô tả ở đó, hệ thống dựa trên trigger ở bảng nền; projection đơn giản có thể dùng cơ chế suy ra mapping tự động, còn cấu trúc nối cần xem xét mapping tương ứng. Các tên annotation này không tự chứng minh một consumer cụ thể hỗ trợ chúng.

Phải tách bốn phát biểu:

| Phát biểu | Bằng chứng tối thiểu | Điều chưa được chứng minh |
| --- | --- | --- |
| CDS tồn tại và active | Đúng entity, phiên bản và cấu trúc đang active | Được phép dùng làm nguồn extraction |
| CDS được cung cấp cho extraction | Metadata và tài liệu áp dụng cho object/release | Có CDC, hỗ trợ mọi loại thay đổi |
| Consumer cho chọn initial và delta | Discovery qua connection dự kiến, mode đúng nguồn/đích | Dữ liệu cập nhật đúng hoặc đủ nhanh |
| Báo cáo được cập nhật đúng hợp đồng | Bộ thử nguồn–đích, khóa, thuộc tính, quyền, độ trễ, phục hồi | Mọi khối lượng và mọi thay đổi tương lai đều được bảo đảm |

Ví dụ, yêu cầu “KPI doanh thu phải đổi khi người phụ trách đổi nhóm vật tư” không chỉ là kiểm tra có dòng bán hàng mới. Nếu nhóm nằm trong bảng master, thiết kế phải có đường làm mới thuộc tính đó và chính sách thời gian rõ ràng.

### 1.2. Viết một câu cam kết có thể bác bỏ

Câu mơ hồ:

> CDS có CDC nên dữ liệu luôn tức thời và không mất thay đổi.

Câu có thể nghiệm thu trong tình huống học tập:

> Với tuyến và phiên bản nêu trong hồ sơ CDC-READY-01, bảng hiện trạng phải bắt kịp trạng thái nguồn đã commit, giữ khóa dòng và dấu tiền. Trong tải thử được duyệt, thay đổi loại insert, update và delete thuộc phạm vi phải xuất hiện đúng ở đích trước hạn 5 phút từ commit; đổi nhóm sản phẩm phải được phản ánh theo chính sách master hiện tại trước khi công bố phiên báo cáo. Nếu không có bằng chứng hoàn chỉnh hoặc đường cập nhật bị gián đoạn, phiên mới chưa được chứng nhận đầy đủ.

Mốc 5 phút là **tiêu chí của ví dụ**, không phải SLA mặc định SAP. “Bắt kịp trạng thái” cũng không có nghĩa CDC là sổ audit giữ mọi trạng thái trung gian. Muốn giữ lịch sử từng lần chỉnh sửa phải có yêu cầu và thiết kế được hỗ trợ riêng.

## 2. Sáu cổng tiền kiểm CDS

### 2.1. G1 — Xác định đúng tuyến nguồn tới đích

Phiếu tiền kiểm cần ghi tối thiểu:

```text
ReadinessId: CDC-READY-01
Source: S4T / client 100
EditionRelease: SAP S/4HANA on-premise 2023, stack thực tế cần xác nhận
Entity: tên kỹ thuật và phiên bản active của đúng CDS được chọn
Connection: định danh connection SAP ABAP dự kiến
Container: CDS_EXTRACTION nếu đó là đường đã được kiểm chứng
Consumer: SAP Datasphere replication flow
Target: bảng hiện trạng trong standard space được duyệt
RequestedMode: Initial and Delta, chỉ chốt khi tuyến/nguồn cho phép
BusinessScope: company 1000 và 2000 cho tài khoản thu nhận được duyệt
ReportScope: company 1000, Status = POSTED
MasterPolicy: nhóm sản phẩm hiện tại tại phiên công bố
TimePolicy: commit nguồn, nhận thay đổi và công bố là ba mốc riêng
EvidenceState: tài liệu / metadata / fixture / runtime, không dùng lẫn
```

`S4T`, các tên bảng và mã hồ sơ dưới đây là thiết kế giả lập. Chúng không xác nhận có hệ SAP thật, không bảo đảm một custom CDS bất kỳ đã được phát hành cho extraction.

[SAP Datasphere: SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html?locale=en-US&version=LATEST) là nơi kiểm tra prerequisite theo nguồn, release và lưu ý hiện hành. Nhóm quản trị phải xác minh stack và các SAP Note liên quan; không sao chép một bộ prerequisite của release khác rồi coi là đã đạt.

Đối với Public Edition, không giả định có quyền sửa CDS chuẩn, cài thành phần hoặc thao tác bảng nền như on-premise. Nếu không có con đường cấu hình được hỗ trợ thì dừng tại cổng này, không tìm cách vượt hạn chế.

### 2.2. G2 — Kiểm tra khả năng extraction và annotation đang có hiệu lực

Đọc **phiên bản active** của đúng entity, không chỉ nội dung transport chưa triển khai. Lưu trạng thái extraction, cơ chế delta và danh sách nguồn phụ thuộc. Khi dùng danh mục như `I_DataExtractionEnabledView`, coi đó là bằng chứng discovery cần ghép với hồ sơ hỗ trợ và phép thử qua consumer, không phải giấy chứng nhận CDC.

[Tài liệu SAP về tải và nhân bản CDS](https://help.sap.com/docs/SAP_DATA_INTELLIGENCE_ON-PREMISE/1c4ff4486dd04e47b32fe406111bfee8/55b2a17f987744cba62903e97dd99aae.html?locale=en-US&state=PRODUCTION&version=3.3.24) mô tả extraction-enabled, danh mục trên và nguyên tắc mapping khóa của bảng nền. Tài liệu này có phạm vi sản phẩm/phiên bản riêng; dùng nó để hiểu cơ chế, không thay ma trận hỗ trợ Datasphere của G1.

Cần trả lời:

- Annotation thuộc entity đang chọn hay chỉ xuất hiện trong một lớp dưới?
- Cơ chế được cấu hình là CDC, generic delta hay chỉ initial?
- Entity, phần mở rộng và các bảng phụ thuộc đang cùng phiên bản nào?
- Một lớp wrapper hoặc extension vừa thêm có làm thay đổi cấu trúc đã đánh giá không?
- Connection runtime nhìn thấy đúng entity và metadata nào?

Không tự thêm annotation vào view chuẩn chỉ để hiện ra lựa chọn delta. Việc thay đổi nguồn cần quy trình phát triển, kiểm thử và triển khai được cho phép.

### 2.3. G3 — Xác minh hạt, khóa và cấu trúc truy vấn

Trước hết viết bằng lời: “một dòng đầu ra đại diện cho gì?”. Nếu không trả lời được, chưa thể xác định cách thay đúng một dòng khi nguồn đổi.

Trong mẫu, hạt là một dòng tài liệu của bảng custom học tập. Khóa nghiệp vụ mang theo hệ thống và client nguồn; bên trong bảng chính còn có công ty, năm tài chính, số tài liệu và số dòng. Hai công ty có thể dùng cùng số tài liệu. Không thay khóa bằng `Amount`, ngày cập nhật hoặc ID do mỗi lần tải sinh ra.

Với cấu trúc phức tạp, lập danh sách những yếu tố cần được đánh giá thay vì tuyên bố “view nào cũng CDC được”: join, cardinality, filter, biểu thức tính, aggregation, union, table function và bảng phụ thuộc. Khả năng dùng từng cấu trúc phải theo tài liệu đúng cơ chế/release. Không mặc định mọi cấu trúc phức tạp đều bị cấm, cũng không coi việc SQL chạy đúng là bằng chứng CDC hỗ trợ.

[SAP KBA 3613288, phần preview công khai](https://userapps.support.sap.com/sap/support/knowledge/en/3613288) ghi nhận các triệu chứng như nguồn quá phức tạp cho automatic CDC, không có delta hoặc không thấy lựa chọn initial-and-delta. Phần preview là đầu mối chẩn đoán, không cung cấp toàn bộ cách sửa; không tuyên bố đã áp dụng nội dung yêu cầu đăng nhập khi chưa đọc được.

### 2.4. G4 — Đánh giá mapping thay đổi từ bảng nền tới dòng CDS

Hai câu hỏi khác nhau:

1. Bản ghi nào ở bảng nền đã đổi?
2. Những dòng đầu ra CDS nào bị tác động bởi thay đổi đó?

Bảng master đổi một dòng có thể làm nhiều dòng fact phải hiện thuộc tính mới. Chỉ theo dõi bảng chính sẽ bỏ sót tác động này nếu thuộc tính được nhúng vào bản sao mà không có đường làm mới khác.

Bảng kiểm mapping minh họa, **không phải mã triển khai hoàn chỉnh**:

| Bảng nguồn giả lập | Vai trò trong thiết kế | Khóa bảng cần kiểm | Trường CDS tương ứng | Câu hỏi nghiệm thu |
| --- | --- | --- | --- | --- |
| ZEDU_ITEM | Main, một dòng tài liệu | CompanyCode, FiscalYear, Document, Item; client theo cơ chế nguồn | CompanyCode, FiscalYear, Document, Item | Thay R02 chỉ cập nhật đúng một dòng, không đè R05 khác công ty |
| ZEDU_PRODUCT | Thuộc tính nối theo Product | Product; client theo cơ chế nguồn | Product | Đổi nhóm P10 tác động đủ R01/R02/R05, không sinh thêm tiền |
| ZEDU_PRODUCT_TEXT | Nguồn tên riêng trong phương án tách | Product, Language | Product và Language ở dimension tên | Đổi tên chỉ đổi nhãn; lấy đúng một ngôn ngữ, không nhân fact |

Trong mapping CDC tường minh của tài liệu Analytics Annotations, hai danh sách `viewElement` và `tableElement` phải tương ứng cả độ dài lẫn thứ tự; khóa bảng logging có quy tắc xử lý client riêng. Vai trò main và bảng nối không thay cho việc kiểm chứng quan hệ một-một theo hạt. Không bỏ bớt khóa chỉ vì một mẫu nhỏ chưa có trùng.

Bài không chép một khối annotation “dùng được ngay”: tên bảng, kiểu entity, client handling và cấu trúc thực tế cần người phát triển kiểm chứng trong release dự án. Một annotation đúng cú pháp vẫn có thể mô tả sai quan hệ.

### 2.5. G5 — Kiểm tra consumer, mode và giới hạn khác

[Creating a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/25e2bd7a70d44ac5b05e844f9e913471.html) cần được mở ở tài liệu đúng tenant/version. Trang chính thức nêu giới hạn input parameter của replication flow; vì vậy không suy rằng view có tham số ngày chốt vẫn dùng được chỉ vì chạy được trong công cụ preview. Cũng không nhầm Data Flow với Replication Flow.

Khi ghi hồ sơ, lưu source connection, container, entity được discovery, mode có thể chọn và thông báo thật. Thiếu mode delta là **HOLD cần giải thích**, không phải lý do để đổi nhãn job full thành CDC.

Một tuyến khác không được kế thừa bằng chứng máy móc. [SQL service exposure](https://help.sap.com/docs/abap-cloud/abap-integration-connectivity/creating-replication-flow-for-sql-service-exposure) có container `SQL_SERVICE` và điều kiện delta riêng, trong đó tài liệu nhắc `@DataIntegration.deltaReplication.intended: true` cho entity hỗ trợ delta. Không lấy annotation của tuyến SQL service để chứng nhận đường CDS extraction cổ điển, hoặc làm ngược lại.

### 2.6. G6 — Chứng minh hành vi và giới hạn vận hành

Cổng cuối bao gồm:

- Initial tạo đúng nền để nhận thay đổi; không có khoảng trống ở ranh giới khởi tạo.
- Insert, update và trường hợp delete được hỗ trợ tạo đúng trạng thái hiện tại.
- Thay bảng nối/nguồn thuộc tính có kết quả đúng chính sách báo cáo.
- Chạy lại hoặc phục hồi không tạo thêm giao dịch.
- Người dùng ở đích chỉ nhận phạm vi đã duyệt.
- Độ trễ đo từ mốc nguồn tới mốc công bố, không chỉ thời gian chạy một job.
- Nếu không chứng minh được bắt kịp thì chặn chứng nhận phiên mới; giữ rõ trạng thái và mốc phiên trước.

Đối với quyền, [ABAP CDS Access Control](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-access-control?locale=en-US&state=PRODUCTION&version=classic_2025) giải thích phạm vi kiểm soát khi đọc entity và việc không tự động kế thừa bảo vệ qua mọi lớp wrapper. Không suy từ preview bằng người phát triển rằng tài khoản extraction hoặc người xem ở đích có cùng quyền. Kiểm tra đúng đường đã được phê duyệt, không tắt kiểm soát để ép kết quả.

## 3. Ví dụ hoàn chỉnh: thẩm định CDS trước khi hứa cập nhật

### 3.1. Yêu cầu và hai phương án

Nhóm cần báo cáo giá trị có dấu, theo **nhóm sản phẩm hiện tại**, cho công ty 1000. Tài khoản thu nhận trong tình huống được duyệt đọc 1000 và 2000 vào vùng raw hạn chế; người xem U1000 chỉ đọc công ty 1000. Không mở raw cho U1000 để chữa chênh lệch.

Có hai phương án cần khảo sát:

- **J — CDS đã nối ProductGroup.** Một dòng vẫn phải là một dòng tài liệu. Cần bằng chứng cấu trúc CDC/mapping phù hợp và phép thử thay bảng master. Chưa có bằng chứng thì không chốt automatic CDC.
- **R — CDS dòng thô và nguồn master riêng.** Thu nhận dòng tài liệu và dimension sản phẩm độc lập, ghép ở đích theo Product. Cần kiểm chứng từng nguồn, chính sách phiên và cổng công bố khi hai luồng chưa bắt kịp. Tách nguồn không tự tạo snapshot nhất quán giữa hai luồng.

Cả hai là phương án thiết kế, chưa có phương án nào “đã chạy SAP thành công” trong bài. Phần số liệu tiếp theo là oracle tự chứa để bác bỏ cách xử lý sai và chuẩn bị bộ kiểm thử thật.

### 3.2. Fixture ban đầu S0

Mọi amount dưới đây là EUR, cùng measure giá trị có dấu; không quy đổi tiền. Hệ thống S4T/client 100 và FY2027 áp dụng cho tất cả dòng. Alias R01… chỉ giúp đọc bảng; khóa đầy đủ vẫn phải giữ.

| Alias | CompanyCode | Document/Item | Product | Status | Amount EUR |
| --- | --- | --- | --- | --- | ---: |
| R01 | 1000 | 900001/001 | P10 | POSTED | 120.00 |
| R02 | 1000 | 900002/001 | P10 | POSTED | 80.00 |
| R03 | 1000 | 900003/001 | P20 | POSTED | -20.00 |
| R04 | 1000 | 900004/001 | P20 | POSTED | 50.00 |
| R05 | 2000 | 900001/001 | P10 | POSTED | 70.00 |
| R06 | 1000 | 900006/001 | P30 | POSTED | 30.00 |
| R07 | 1000 | 900007/001 | P30 | POSTED | -30.00 |
| R08 | 1000 | 900008/001 | P40 | PARKED | 40.00 |

Master S0: P10 thuộc A; P20 thuộc B; P30 thuộc C; P40 thuộc D. Mỗi Product đúng một dòng hiện tại; dimension tên được lọc một ngôn ngữ theo hợp đồng. Fixture không mô phỏng đầy đủ cấu trúc vật tư chuẩn SAP.

```text
Raw S0: 8 dòng / 8 khóa
Dương = 390.00; âm = -50.00; thuần = 340.00 EUR
Report S0: CompanyCode=1000 AND Status=POSTED
Khóa = R01,R02,R03,R04,R06,R07
6 dòng; dương 280.00; âm -50.00; thuần 230.00 EUR
Nhóm: A=200.00, B=30.00, C=0.00 (nhưng C có hai dòng)
```

R01 và R05 cùng Document/Item nhưng khác công ty. R06/R07 triệt tiêu tiền, không triệt tiêu sự tồn tại của hai chứng từ.

### 3.3. Những thay đổi được đưa vào S1

Các biến đổi được phép **chỉ trên bảng custom giả lập của bài**. Không diễn giải UPDATE/DELETE ở đây thành hướng dẫn sửa hay xóa chứng từ kế toán SAP đã hạch toán. Chứng từ nghiệp vụ thật phải theo quy trình được hệ thống và tổ chức cho phép.

| Mã | Thay đổi của fixture từ S0 đến S1 | Tác động cần giữ |
| --- | --- | --- |
| U1 | Amount R02 từ 80 thành 95 | Một khóa được cập nhật, chênh +15; không thêm bản R02 thứ hai |
| I1 | Thêm R09: 1000/2027/900009/001, P20, POSTED, +25 | Thêm một khóa |
| D1 | Xóa vật lý R04 khỏi bảng custom | Đích hiện trạng không còn R04 sau bắt kịp |
| M1 | Master P10 từ nhóm A sang Z, item không đổi timestamp | Thuộc tính hiện tại của R01/R02/R05 đổi; tiền không tăng |
| U2 | R08 từ PARKED sang POSTED, amount vẫn 40 | Raw không tăng tiền; report nhận thêm R08 |
| I2 | Thêm R10: 1000/2027/900010/001, P10, POSTED, -120; tham chiếu R01 | Giữ R01 lẫn R10; đây là dòng điều chỉnh âm, không phải delete |

Từ S0 đến S1 của phần này **cộng đủ các thay đổi trên**. Các ca độc lập ở mục 5 thì phải khởi tạo lại theo mô tả riêng.

Kết quả trạng thái S1:

```text
Raw: R01,R02,R03,R05,R06,R07,R08,R09,R10
9 dòng / 9 khóa
340 +15 +25 -50 -120 = 210.00 EUR
Dương 380.00; âm -170.00

Report: R01,R02,R03,R06,R07,R08,R09,R10
8 dòng / 8 khóa
230 +15 +25 -50 +40 -120 = 140.00 EUR
Dương 310.00; âm -170.00
Nhóm hiện tại: Z=95.00, B=5.00, C=0.00, D=40.00
```

Nhóm Z gồm R01 120, R02 95, R10 -120. Nhóm B gồm R03 -20 và R09 +25. Nhóm C vẫn phải truy được R06/R07 dù tổng là 0.

Nếu report còn 190 EUR thì một giả thuyết là R04 chưa bị loại; cần kiểm khóa R04 để xác nhận. Không kết luận chỉ bằng chênh +50 vì một lỗi khác cũng có thể tạo cùng số.

### 3.4. Ca bảng nối không được che bởi tổng tiền

Khởi tạo lại S0 và chỉ chạy M1. Kỳ vọng:

- Raw vẫn tám khóa/340 EUR; report vẫn sáu khóa/230 EUR.
- R01/R02 trong report đổi A sang Z; R05 trong raw cũng có nhóm hiện tại Z nếu bản sao có thuộc tính đó.
- Nhóm report là Z200/B30/C0, không phải A200/B30/C0.
- Item có thể không đổi `LastChangedAt`; bộ thử phải tác động đúng nguồn master, không chỉnh item phụ để “đánh thức” pipeline.

Với J, phải chứng minh thay master làm dòng đầu ra được phản ánh đúng qua cơ chế đã hỗ trợ. Với R, phải chứng minh nguồn master được làm mới rồi report ghép đúng phiên. Nếu chỉ một bên bắt kịp thì chưa công bố phiên đã hoàn tất cả hai.

Đổi tên tiếng Việt là phép thử khác M1. Nếu tên không nhúng trong CDS fact mà nằm ở dimension riêng, sự kiện tên thuộc đường cập nhật dimension. Không yêu cầu fact tự phát thêm giao dịch khi nhãn đổi.

### 3.5. Bốn quyết định thiết kế và lý do

1. **Giữ hạt dòng và khóa đầy đủ.** Cùng số tài liệu giữa công ty không được cập nhật chéo. Tổng tiền không nhận diện được một dòng.
2. **Tách trạng thái raw và điều kiện report.** Với phạm vi thu nhận đã duyệt, giữ Status để xử lý dòng đi vào/ra report ở đích. Nếu filter tại nguồn, phải kiểm chứng semantics thay đổi phạm vi, không giả định CDC tự xóa dòng đã rời filter.
3. **Kiểm master riêng với ca chỉ đổi master.** Nếu đồng thời sửa amount hoặc item timestamp, không chứng minh được cơ chế nào thực sự cập nhật thuộc tính.
4. **Công bố sau cổng tập khóa và độ mới.** Hai luồng xanh riêng lẻ không bảo đảm một phiên report nhất quán. Lưu manifest phiên item/master, phạm vi và mốc công bố; không chỉ lấy giờ refresh trên giao diện.

```mermaid
flowchart TD
    A["Chốt hợp đồng nguồn và report"] --> B["Kiểm release và tuyến hỗ trợ"]
    B --> C["Đọc cấu trúc CDS active"]
    C --> D["Kiểm khóa và mapping bảng nền"]
    D --> E{"Đủ bằng chứng tiền kiểm?"}
    E -- Chưa --> H["HOLD và ghi phần thiếu"]
    E -- Có --> F["Nạp initial phạm vi thử"]
    F --> G["Thử fact và master riêng"]
    G --> I["Đối chiếu khóa, tiền, thuộc tính và quyền"]
    I --> J{"Đủ và bắt kịp?"}
    J -- Không --> H
    J -- Có --> K["Bàn giao cam kết có giới hạn"]
```

## 4. Quy trình chạy thử và hồ sơ bàn giao

### 4.1. Trước thay đổi

Chọn môi trường thử và đối tượng được phép thay đổi. Chủ nguồn chấp thuận bộ ca; tài khoản thu nhận và người xem được xác định từ đầu. Nếu không có quyền tạo/thay fixture thì thực hiện phần thiết kế và ghi NOT_TESTED cho runtime, không tìm tài khoản khác để vượt quyền.

Lưu phiên bản CDS, mapping, các nguồn phụ thuộc, connection/container/mode và cấu hình đích. Kiểm initial S0 theo đúng oracle. Nếu initial sai, dừng phép thử delta: nền sai sẽ khiến kết luận về thay đổi không có giá trị.

Không xóa subscription hoặc khởi tạo lại pipeline để làm sạch dấu vết mà không theo thủ tục được hỗ trợ. Trạng thái nguồn/consumer và bằng chứng phục hồi là một phần hồ sơ.

### 4.2. Khi kích hoạt thay đổi

Với mỗi ca, lưu:

```text
CaseId / BaselineId
SourceEntityVersion / MappingVersion
ChangeKind và khóa bị tác động
SourceCommitObservedAt, độ chính xác và căn cứ mốc đó
ConsumerRunOrSubscriptionRef
TargetCaughtUpObservedAt
PublicationVersion / PublishedAt
ExpectedKeys / ExpectedAmount / ExpectedAttributes
Actual result và đường dẫn bằng chứng đúng quyền
PASS / FAIL / BLOCKED / NOT_TESTED, lý do, người xử lý
```

Không lấy đồng hồ người thao tác làm commit time nếu không có bằng chứng tương ứng. Nếu chỉ đo được từ lúc gửi thay đổi, nêu rõ giới hạn đo. Các timestamp ở hai hệ phải được hiểu cùng chuẩn và độ chính xác.

Có thể hệ thống gộp những thay đổi liên tiếp thành trạng thái cuối. Trong ca R02 80→90→95, hợp đồng hiện trạng đòi cuối cùng chỉ một R02=95; nó không đòi phải thấy hai bản sự kiện riêng nếu tuyến không cam kết audit từng chuyển tiếp.

### 4.3. Cổng nghiệm thu đã điền cho fixture

| Cổng | Given — điều kiện | When — thao tác | Then — kỳ vọng và cách kết luận |
| --- | --- | --- | --- |
| G1 | Chưa có hồ sơ stack thật cho S4T | Rà soát release/security prerequisites | HOLD hỗ trợ runtime; không gắn nhãn PASS từ bài viết |
| G2 | S0 và phiên CDS/mapping được chốt | Initial đúng đường consumer dự kiến | Raw 8/340, report 6/230, đủ khóa và thuộc tính; sai thì FAIL nền |
| G3 | S0, chỉ M1 | Đợi nguồn master và report bắt kịp | Sáu khóa/230 nhưng Z200 thay A200; giữ A là FAIL thuộc tính |
| G4 | S0, đủ U1/I1/D1/M1/U2/I2 | Áp thay đổi đến S1 | Raw 9/210; report 8/140, nhóm Z95/B5/C0/D40, R04 vắng và R01/R10 cùng tồn tại |
| G5 | S1 đã đúng | Chạy lại/tiếp tục theo cơ chế hỗ trợ | Trạng thái vẫn 9/210 và 8/140; không append lại ảnh sau |
| G6 | Ca M1, master chưa được xác nhận bắt kịp | Yêu cầu công bố phiên mới | Chặn nhãn hoàn tất; giữ mốc và trạng thái phiên trước, không công bố “đã đồng bộ” |
| G7 | U1000 chỉ được company 1000 | Đọc report và export theo thiết kế | Đúng tám khóa S1/140, không có R05 hay dữ liệu company 2000 |
| G8 | Ca runtime đã thu đủ bằng chứng thời gian | Đo commit→công bố | So với 5 phút của phạm vi thử; thiếu mốc đo thì BLOCKED/NOT_TESTED, không tự ghi đạt |

**Phiếu quan sát mẫu CDC-READY-01-V1:** các kết quả dưới đây là **giả lập để minh họa cách quyết định**, không phải log hoặc bằng chứng đã chạy trên SAP. Mỗi hàng dùng baseline riêng được ghi rõ; không cộng các ca độc lập hoặc coi kết quả của phương án R là đã sửa xong phương án J.

| Lần thử và baseline | Quan sát giả lập được giữ trong hồ sơ | Quyết định và bước tiếp theo |
| --- | --- | --- |
| G3/J-M1-01: S0, chỉ M1 | Report đủ sáu khóa, 230 EUR nhưng vẫn A200/B30/C0; item không đổi | FAIL thuộc tính của J. Giữ version/mapping và quan sát cũ; chưa cam kết CDC phản ánh master. Đánh giá mapping được hỗ trợ hoặc phương án R, không sửa item để kích cập nhật giả. |
| G3-R/R-M1-02: khởi tạo lại S0 với phương án R đã xác định phiên item/master, chỉ M1 | Master đã ở M1; report đúng sáu khóa, Z200/B30/C0, từng amount không đổi | PASS phần oracle cập nhật master của R; J vẫn chưa đạt. Khi chạy thật, phải thay quan sát này bằng bằng chứng của đúng nguồn master, connection và phiên report R. |
| G4/S1-01: đủ sáu biến đổi tới S1 | Raw chỉ bảy khóa/210; report sáu khóa/140 do mất R06/R07 | FAIL độ đầy đủ dù cả hai net khớp. Không thêm dòng bù 0; rà nguyên nhân mất cặp +30/-30, giữ manifest nguồn và tập thiếu. |
| G4-R/S1-02: cùng S1 sau sửa đường gây mất dòng | Raw đúng chín khóa/210; report tám khóa/140; R06=30, R07=-30, R04 vắng; R01/R10 cùng tồn tại; nhóm Z95/B5/C0/D40 | PASS fixture theo tập khóa, từng tiền và thuộc tính. Hồ sơ nối với S1-01, nêu thay đổi đã sửa và bộ ca bị ảnh hưởng; không chỉ thay kết luận FAIL thành PASS. |
| G5/S1-REPLAY: từ trạng thái S1 đúng | Sau tiếp tục/chạy lại, raw vẫn chín khóa/210, report tám khóa/140; mỗi khóa chỉ một trạng thái hiện tại | PASS tính không nhân bản của fixture trong ca đã thử. Cần bằng chứng phục hồi riêng theo thủ tục hỗ trợ trước khi ký runtime. |
| G8/TIME-01: chưa có mốc commit nguồn tin cậy | Chỉ biết thời gian job hoặc giờ refresh, chưa đo được commit→công bố | NOT_TESTED cho cam kết 5 phút. Không lấy kết quả số học đúng để ký độ trễ, và không đặt một timestamp giả vào phiếu. |

Người kiểm thử xác nhận oracle, khóa và các vòng sửa lỗi; người phụ trách nguồn xác nhận cấu trúc/release/mapping; người nhận báo cáo xác nhận chính sách nhóm hiện tại và phạm vi công bố. Đây là trách nhiệm của tình huống học tập, không phải tên role SAP mặc định. Chỉ bàn giao **bộ thiết kế kiểm thử** ở giai đoạn này: hỗ trợ tuyến, quyền hiệu lực, độ trễ và phục hồi thực vẫn HOLD/NOT_TESTED cho tới khi có bằng chứng tương ứng. Đổi J sang R phải mở phiên đánh giá mới cho các cổng bị ảnh hưởng, không kế thừa nhãn PASS không còn đúng phạm vi.

**Kết luận mẫu của bài:** oracle S0/S1 và các cổng trên đủ để chuẩn bị kiểm thử tích hợp. Chưa có kết quả runtime SAP trong bài nên không ký hỗ trợ, khả năng CDC của entity thật, độ trễ hay phục hồi. Nếu triển khai J không qua ca M1, giữ FAIL/HOLD theo bằng chứng; đánh giá sửa mapping hoặc phương án R trong quy trình được hỗ trợ rồi chạy lại cổng liên quan. Đổi phương án không được xóa lịch sử ca thất bại hoặc coi các kết quả cũ tự áp dụng cho cấu trúc mới.

### 4.4. Khi chưa đạt điều kiện

Phương án thay thế phải giữ câu hỏi nghiệp vụ:

- Chọn nguồn dòng có khả năng extraction/delta phù hợp hơn, master cập nhật riêng.
- Dùng full snapshot được hỗ trợ trong phạm vi được duyệt nếu đáp ứng độ mới và tác động nguồn. Đây không phải CDC; phải đổi cam kết, số kiểm soát và cách phục hồi tương ứng.
- Giữ báo cáo theo phiên chốt có nhãn mốc dữ liệu thay vì giả làm cập nhật liên tục.
- Tách nhu cầu báo cáo tổng hợp khỏi nguồn trích xuất dòng khi analytical view không phù hợp đường thu nhận.

Không hạ yêu cầu âm thầm. Nếu phương án mới chỉ cập nhật mỗi ngày còn yêu cầu là 5 phút, đó là khoảng cách cần quyết định, không phải nghiệm thu thành công.

## 5. Bộ ca kiểm thử độc lập

Mỗi dòng bắt đầu từ S0, trừ khi ghi S1. Không cộng kết quả của các dòng này thành “tổng sai lệch”. Các ca metadata và vận hành chỉ thực hiện trong môi trường được phép.

| Ca | Thay đổi hoặc điều kiện duy nhất | Kết quả cần kiểm |
| --- | --- | --- |
| T01 | Initial S0 | Raw 8/340; report 6/230; đúng đầy đủ khóa |
| T02 | R02 80→95 | Raw 355; report 245; count không đổi; R02 chỉ một dòng |
| T03 | Chỉ thêm R09 +25 | Raw 9/365; report 7/255 |
| T04 | Chỉ delete vật lý R04 trong bảng custom | Raw 7/290; report 5/180; R04 không còn |
| T05 | Chỉ M1 | Tiền 340/230 không đổi; nhóm A200 của report chuyển Z200 |
| T06 | Chỉ đổi tên P10 trong dimension tiếng Việt | Tiền/count không đổi; đúng tên ở đường tiêu thụ, không nhân theo ngôn ngữ |
| T07 | R08 PARKED→POSTED | Raw 8/340; report 7/270, có R08 |
| T08 | R02 POSTED→PARKED | Raw 8/340; report 5/150, không còn R02 trong report |
| T09 | Chỉ thêm R10 -120 tham chiếu R01 | Raw 9/220; report 7/110; giữ cả R01/R10 |
| T10 | Từ S1, làm mất R06/R07 | Report còn 6 khóa/140: FAIL dù tổng đúng |
| T11 | Từ S1, bỏ R01 lẫn R10 như một thao tác hủy | Report còn 6 khóa/140: FAIL vì mất hai dòng hợp lệ |
| T12 | R02 80→90→95 nhanh | Cuối cùng một khóa R02=95, report 245; không suy phải có hai event audit |
| T13 | Master P10 có hai dòng cùng khóa hiện tại trong dữ liệu thử lỗi | Chặn quan hệ không duy nhất; không chia tổng để che nhân dòng |
| T14 | Phiên CDS đổi thêm join hoặc extension | Đánh giá lại G2–G5 và thử nguồn phụ thuộc; không kế thừa PASS automatic cũ |
| T15 | Runtime không thấy entity hoặc chỉ hiện Initial Only | HOLD ở tiền kiểm; thu bằng chứng metadata/quyền/hỗ trợ, không gắn nhãn CDC |
| T16 | R05 khác công ty nhưng cùng số tài liệu R01 | Hai khóa không đè nhau; U1000 không được đọc R05 từ report/export |
| T17 | Từ S0, ngắt đường nhận, thực hiện đủ thay đổi U1/I1/D1/M1/U2/I2 tới S1 rồi tiếp tục theo thủ tục hỗ trợ | Bắt kịp đúng S1, không mất/nhân khóa; lưu giới hạn thời gian, không cam kết chỉ từ job xanh |
| T18 | Không chứng minh được phiên master đã bắt kịp | Không ký phiên report cập nhật hoàn chỉnh; nêu phần còn chờ và mốc dữ liệu |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc dấu hiệu | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Có `dataExtraction.enabled` là hứa CDC | Initial chạy nhưng không nhận thay đổi | Ghi đúng cơ chế delta, consumer mode và chạy ca U/I/D riêng |
| Thêm automatic cho mọi view | Cấu trúc không được xử lý phù hợp | Đánh giá cấu trúc/mapping theo release; không sửa chuẩn tùy tiện |
| Chỉ kiểm bảng main | Master đổi nhóm nhưng report còn nhóm cũ | Chạy ca M1 mà không sửa item; thiết kế đường cập nhật master rõ ràng |
| Bỏ Product vì chỉ cần tổng | Không định vị được thuộc tính hoặc mapping bảng nối | Giữ khóa tham chiếu cần thiết; chứng minh tập dòng sau ghép |
| Gộp Document/Item làm khóa | R01/R05 xung đột giữa công ty | Dùng đúng khóa đầy đủ và kiểm cặp trùng cố ý |
| Nhận ảnh sau rồi cộng như phát sinh | R02 được cộng cả 80 cũ và 95 mới | Áp ngữ nghĩa nguồn đã được xác minh, kiểm một trạng thái cuối theo khóa |
| Thấy số âm là delete | Mất lịch sử điều chỉnh hoặc xóa sai gốc | Phân biệt operation với Amount; kiểm R01/R10 cùng tồn tại |
| Chỉ so net | Mất cặp triệt tiêu vẫn qua | So khóa, count, tiền theo khóa, tổng dương/âm và nhóm |
| Filter nguồn theo trạng thái nhưng không thử đổi phạm vi | Dòng rời filter còn treo hoặc dòng mới vào bị bỏ | Thử T07/T08; chọn vị trí filter phù hợp khả năng và quyền |
| Dùng giờ refresh làm giờ dữ liệu | Story mới tải lại nhưng bản sao vẫn cũ | Giữ commit/nhận/công bố, manifest phiên và bằng chứng bắt kịp |
| Thấy custom/source chuẩn là tin cấu trúc không đổi | Extension có thể làm đánh giá trước không còn đúng | Chốt version active và kiểm lại khi phụ thuộc thay đổi |
| Job xanh là ký toàn bộ | Quyền, master, delete hoặc độ trễ chưa thử | Ghi quyết định riêng theo cổng và danh sách NOT_TESTED |

## Bài thực hành

### Bài 1 — Chứng nhận nào còn thiếu?

Một đội có ảnh preview CDS và ảnh editor cho chọn Initial and Delta. Họ chưa lưu stack nguồn, chưa xem mapping và chưa chạy thay đổi bảng master. Hãy chỉ ra bốn bằng chứng còn thiếu trước khi đồng ý “KPI nhóm sản phẩm cập nhật trong 5 phút”.

### Bài 2 — Tổng đúng nhưng sai dữ liệu

Tại S1, đích A có đủ tám khóa report nhưng giữ nhóm A thay Z cho các dòng P10. Đích B không có R06/R07 nhưng các dòng khác đúng. Hai đích đều hiện 140 EUR. Kết luận từng đích, nêu số khóa và phép thử khiến sai lệch lộ ra.

### Bài 3 — Ảnh sau và trạng thái

Từ raw S0 340 EUR, bản hiện thực lỗi append ảnh sau R02=95 và R08=40; thêm R09=25, R10=-120; bỏ qua delete R04. Tính tổng raw lỗi. Nếu đã sửa delete R04 nhưng chưa sửa append ảnh sau thì còn bao nhiêu? Vì sao không sửa bằng một dòng điều chỉnh tiền?

### Bài 4 — Điều chỉnh âm khác xóa

Chỉ thêm R10 -120 vào S0. Tính raw/report mới và nêu các khóa bắt buộc giữ. Sau đó xét riêng S1: nếu chương trình loại cả R01/R10 thì report còn bao nhiêu dòng, bao nhiêu tiền? Viết một tiêu chí bắt lỗi ngay cả khi tổng khớp.

### Bài 5 — Đổi kiến trúc và phạm vi cam kết

Phương án J thất bại ở ca chỉ đổi master. Đội đề xuất R với item và master độc lập; item đã bắt kịp S1 nhưng master vẫn S0. Có được công bố báo cáo “theo nhóm hiện tại, đã cập nhật đầy đủ” không? Nêu hồ sơ cần bổ sung trước khi ký lại.

## Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án và tiêu chí đối chiếu</summary>

**Bài 1.** Cần bằng chứng đúng tổ hợp edition/release/stack/tuyến/consumer; cấu trúc và annotation active cùng mapping; phép thử initial và thay đổi đầy đủ tới khóa/thuộc tính; đo commit→công bố với tải thử, quyền và chính sách công bố xác định. Riêng master phải thử thay thuộc tính mà không sửa item. Preview và lựa chọn mode chưa chứng minh giới hạn 5 phút hoặc các loại thay đổi cần thiết.

**Bài 2.** A có tám khóa nhưng sai phân nhóm: Z95 phải thay A95 ở S1, B5/C0/D40 giữ đúng. FAIL thuộc tính theo chính sách master hiện tại. B có sáu khóa, tổng vẫn 140 vì mất +30/-30; FAIL độ đầy đủ và truy vết. Phải so tập khóa dự kiến, tiền từng khóa và bảng nhóm, không chỉ count hay net riêng lẻ.

**Bài 3.** `340+95+40+25-120=380 EUR`. Sửa delete R04 cho `380-50=330`, vẫn cao hơn 210 đúng là 120; đó là R02 cũ 80 cộng R08 cũ 40 bị giữ thêm. Trạng thái đúng là chín khóa với mỗi khóa một bản hiện tại, không phải thêm dòng bù -120. Dòng bù làm tổng tạm khớp nhưng không sửa nhóm, status, count và cách xử lý lần chạy sau.

**Bài 4.** Từ S0 chỉ thêm R10: raw chín khóa/220; report bảy khóa/110. R01=120 và R10=-120 đều tồn tại. Riêng S1, loại cặp này làm report sáu khóa/140 thay vì tám khóa/140. GWT: Given S1 phải có R01/R10 và đủ tám khóa, When thu nhận rồi đọc report đúng quyền, Then từng khóa và giá trị phải khớp manifest; thiếu cặp thì FAIL dù tổng là 140.

**Bài 5.** Không. Phần tiền có thể là 140 nhưng nhóm P10 còn A thay Z; hai luồng chưa tạo phiên đúng chính sách. Cần xác minh nguồn master và tuyến cập nhật riêng, phiên item/master, bộ ca chỉ đổi master/text, mapping và cardinality ở đích, cổng công bố, quyền, độ trễ và phục hồi. Giữ kết quả J thất bại, thử lại các cổng bị ảnh hưởng của R; không kế thừa giấy PASS cũ. Có thể giữ phiên cũ với mốc và trạng thái công bố rõ, không đổi nhãn thành đã cập nhật hoàn chỉnh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao generic delta theo một cột thời gian không đồng nghĩa CDC theo bảng nền?
2. Automatic CDC hợp lệ cho một phiên projection có bảo đảm còn đúng sau khi thêm join không?
3. Trong ca master P10 đổi nhóm, vì sao item timestamp không đổi lại là dữ kiện kiểm thử quan trọng?
4. Có bắt buộc nhận mọi trạng thái trung gian 80→90→95 để nghiệm thu bảng hiện trạng không?
5. Vì sao không dùng kết quả ABAP preview bằng người phát triển để kết luận quyền runtime và quyền ở đích?
6. Khi không thấy mode delta, nên ghi quyết định gì thay vì đổi tên một job full?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Chúng có điều kiện và cơ chế khác nhau; thay master hoặc delete có thể không được chứng minh bởi chỉ cột thời gian đang dùng. Phải xác nhận đúng cơ chế/consumer và phạm vi thay đổi.
2. Không. Thay cấu trúc hoặc phụ thuộc là lý do đánh giá lại mapping, hỗ trợ và bộ thử.
3. Nó tránh tình huống sửa item vô tình tạo cập nhật làm che việc đường master thực tế không hoạt động.
4. Không theo hợp đồng hiện trạng của bài; cuối cùng phải một R02=95 đúng và đầy đủ. Audit từng lần thay đổi là yêu cầu khác cần bằng chứng hỗ trợ riêng.
5. Danh tính, đường đọc và lớp bảo vệ có thể khác. Phải kiểm đúng tài khoản thu nhận, entity vào, vùng raw và đường tiêu thụ được duyệt.
6. HOLD với bằng chứng nguồn/metadata/quyền/mode cần làm rõ; không cam kết CDC hoặc tự thay đổi nguồn ngoài quy trình.

</details>

## Checklist nghiệm thu tiền kiểm CDC

- [ ] Xác định edition, release, stack và đúng CDS/version active.
- [ ] Chốt source connection, container, consumer, target và mode thực sự được hỗ trợ.
- [ ] Phân biệt extraction-enabled, generic delta và CDC; không dựa vào tên view.
- [ ] Liệt kê bảng nguồn phụ thuộc và thay đổi nghiệp vụ cần phản ánh.
- [ ] Viết hạt và khóa đầy đủ, giữ amount–currency và dấu.
- [ ] Kiểm automatic hoặc mapping tường minh theo cấu trúc/release thực tế.
- [ ] Kiểm điều kiện join, khóa bảng nối và quan hệ không nhân/mất dòng.
- [ ] Thử initial trước khi dùng kết quả delta.
- [ ] Thử insert, update, delete giả lập, số âm và chạy lại đúng ngữ nghĩa.
- [ ] Thử master/text riêng mà không tác động item để che lỗi.
- [ ] Thử dòng đi vào/ra phạm vi khi trường filter thay đổi.
- [ ] So khóa, count, từng amount, dương/âm và thuộc tính, không chỉ tổng cuối.
- [ ] Đo độ trễ đúng mốc; nêu chính xác tải thử và phần chưa kiểm.
- [ ] Kiểm quyền thu nhận và quyền người xem ở đích, không mở rộng ngầm.
- [ ] Có cổng chặn công bố, phương án phục hồi/thay thế và quyết định ký có phạm vi.
- [ ] Giữ quan sát thất bại và retest nối đúng baseline/version; không dùng PASS fixture thay bằng chứng runtime.

## Tài liệu tham khảo

Các nguồn dưới đây xác minh khả năng và giới hạn sản phẩm. Fixture, tên bảng ZEDU, phép tính và bộ cổng của bài là thiết kế học tập độc lập, không phải cấu hình SAP chuẩn hay kết quả đã chạy trên tenant. Đối chiếu tài liệu đúng release; phần preview KBA không thay nội dung đầy đủ yêu cầu đăng nhập.

1. [SAP Help — Analytics Annotations, ABAP Programming Model for SAP Fiori](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/c2dd92fb83784c4a87e16e66abeeacbd.html): extraction, generic delta, CDC automatic và mapping.
2. [SAP Help — Loading and Replicating Data from ABAP CDS Views in SAP S/4HANA, Data Intelligence 3.3.24](https://help.sap.com/docs/SAP_DATA_INTELLIGENCE_ON-PREMISE/1c4ff4486dd04e47b32fe406111bfee8/55b2a17f987744cba62903e97dd99aae.html?locale=en-US&state=PRODUCTION&version=3.3.24): nguyên tắc bảng nền/khóa và danh mục extraction trong phạm vi sản phẩm đó.
3. [SAP Help — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html?locale=en-US&version=LATEST): prerequisite và lưu ý theo nguồn ABAP.
4. [SAP Help — Creating a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/25e2bd7a70d44ac5b05e844f9e913471.html): đối tượng nguồn, quyền, mode và giới hạn input parameter.
5. [SAP Help — Creating a Replication Flow for SQL Service Exposure](https://help.sap.com/docs/abap-cloud/abap-integration-connectivity/creating-replication-flow-for-sql-service-exposure): tuyến SQL_SERVICE và điều kiện delta riêng của CDS view entity.
6. [SAP KBA 3613288 — ABAP CDS CDC: How to define a usable CDS view with ChangeDataCapture](https://userapps.support.sap.com/sap/support/knowledge/en/3613288): preview triệu chứng complex view, thiếu delta và discovery.
7. [SAP KBA 3467525 — Definition of view is too complex for automatic CDC](https://userapps.support.sap.com/sap/support/knowledge/en/3467525): preview một lỗi runtime ở tuyến S/4 Cloud–Datasphere; không suy tên standard hay automatic là đủ.
8. [SAP Help — ABAP CDS Access Control](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-cds-access-control?locale=en-US&state=PRODUCTION&version=classic_2025): phạm vi kiểm soát và giới hạn suy luận quyền qua các lớp entity.
9. [SAP Help — Add the Source for a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/749638060e8746e48b0f9bf0e50c6d0c.html): connection/container/object và điều kiện nguồn được consumer nhìn thấy.
