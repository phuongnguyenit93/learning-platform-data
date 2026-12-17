# Phân biệt nguồn dữ liệu giao dịch với dữ liệu chủ

> **Trọng tâm bài học:** chọn đúng nguồn tạo ra số tiền và đúng nguồn giải thích số tiền đó trước khi thiết kế trích xuất dữ liệu SAP. **Nguyên tắc cốt lõi:** chứng từ quyết định tập phát sinh; dữ liệu chủ, văn bản và phân cấp bổ sung ngữ nghĩa theo khóa, ngôn ngữ và thời gian đã chốt. Có đủ tên vật tư không chứng minh đã lấy đủ giao dịch, và tổng tiền không đổi không chứng minh phân loại vẫn đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại một yêu cầu dữ liệu thành giao dịch, thuộc tính chủ, văn bản và phân cấp bằng hạt dữ liệu và câu hỏi nghiệp vụ.
2. Lập danh mục nguồn có khóa, ngữ nghĩa thời gian, cơ chế cập nhật và bằng chứng hỗ trợ cho từng thành phần.
3. Đối chiếu tổng và tập khóa trước/sau bổ sung dữ liệu chủ, phát hiện mất dòng, nhân dòng và phân loại sai.
4. Phân biệt báo cáo theo thuộc tính tại ngày giao dịch với báo cáo nhìn lại theo cơ cấu hiện tại.
5. Thiết kế nghiệm thu khi master đến muộn, đổi thuộc tính, đổi text hoặc ngừng sử dụng, mà không bịa giao dịch mới.

## 1. Bắt đầu từ câu hỏi mà nguồn phải trả lời

Một nhóm nhận yêu cầu: “Đưa doanh thu SAP lên SAP Analytics Cloud, phân tích theo nhóm sản phẩm, hiển thị tên tiếng Việt và cho xem chi tiết chứng từ.” Họ tìm được một nguồn có mã sản phẩm, tên và nhóm; bản xem trước có đủ các sản phẩm đang bán. Nguồn đó vẫn chưa trả lời được doanh thu tháng này: danh mục sản phẩm không mang tập khoản mục hóa đơn, dấu điều chỉnh, kỳ và trạng thái đã hạch toán.

Một nguồn khác có đủ khoản mục, số tiền và mã sản phẩm nhưng không có tên hoặc nhóm. Nguồn này có thể phù hợp cho phần phát sinh, nhưng chưa hoàn thành yêu cầu giải thích. Quyết định đúng thường không phải chọn một trong hai nguồn, mà là **chọn hai nguồn khác vai trò và đặc tả quan hệ giữa chúng**.

Trong bài, “giao dịch” là dữ liệu về sự kiện hoặc trạng thái nghiệp vụ ở hạt xác định; “dữ liệu chủ” mô tả các đối tượng được nhiều giao dịch tham chiếu. Dữ liệu chủ thường ít biến động hơn phát sinh, nhưng không đồng nghĩa bất biến, không có số hoặc luôn nhỏ. Một vật tư có thể đổi nhóm; một đối tác có thể đổi tên; một trung tâm chi phí có thể đổi cấp quản lý theo thời gian.

SAP BW/4HANA phân biệt các thành phần master như attributes, texts và hierarchies. SAP Datasphere cũng có ngữ nghĩa Fact, Dimension, Text và Hierarchy cho mô hình phân tích. Đây là các điểm tựa để phân loại; không phải lời hứa rằng mọi nguồn vật lý của mọi edition đều đã tách sẵn đúng bốn tệp. Xem nguồn [1], [2], [3].

### 1.1. Bốn câu hỏi phân loại nhanh

| Câu hỏi | Nguồn cần tìm | Ví dụ đầu ra | Điều chưa được suy ra |
| --- | --- | --- | --- |
| Điều gì đã phát sinh, vào ngày nào, với bao nhiêu tiền? | Giao dịch hoặc nguồn số dư/snapshot đúng định nghĩa | Dòng hóa đơn có dấu và mã tiền | Có đủ tên, nhóm lịch sử hay quyền đọc master |
| Mã này thuộc loại/nhóm nào, có thuộc tính gì? | Thuộc tính dữ liệu chủ | Nhóm sản phẩm, đơn vị cơ sở | Có giao dịch trong kỳ hay doanh thu của mã |
| Mã này được gọi thế nào trong ngôn ngữ đang xem? | Văn bản mô tả | Tên tiếng Việt hoặc tiếng Anh | Mỗi mã chỉ có một dòng text cho mọi ngôn ngữ |
| Mã này nằm dưới nút nào trong cây phân tích? | Phân cấp và có thể cả danh mục phân cấp | Quan hệ cha–con, phiên bản cây | Chỉ có một cây, một ngày hiệu lực hoặc một cha trong mọi mô hình |

Các đối tượng trên có thể đi qua cùng một kết nối. Cùng kết nối không làm chúng có cùng hạt, cùng khóa hoặc cùng cách cập nhật.

### 1.2. Những dấu hiệu không đủ để kết luận

- Có một cột số không có nghĩa là nguồn giao dịch. Trọng lượng chuẩn, hạn mức hoặc hệ số quy cách có thể là thuộc tính của đối tượng; không tùy ý cộng theo số lần đối tượng xuất hiện.
- Có ngày thay đổi không có nghĩa là nguồn lưu mọi phiên bản lịch sử. Đó có thể chỉ là thời điểm sửa bản hiện tại.
- Tên view có chữ “Product”, “Customer”, “Item” hoặc “Text” chỉ là dấu hiệu tìm kiếm. Phải đọc mô tả hạt, khóa và khả năng sử dụng được công bố.
- `I_` hay `C_` trong tên CDS không thay thế kiểm tra nguồn đã được phát hành, hỗ trợ trích xuất và phù hợp công cụ tiêu thụ.
- Một báo cáo tổng hợp từ giao dịch không phải master. Nếu yêu cầu truy đến dòng chứng từ, tổng tháng theo sản phẩm có thể đã mất độ chi tiết cần thiết.
- Giá trị giúp nhập liệu hoặc value help không tự động là nguồn master đầy đủ để làm kho dữ liệu. Supported capabilities là căn cứ chọn theo mục đích, không chỉ dựa vào việc xem trước được dữ liệu [4].

## 2. So hạt, khóa và phép tổng hợp trước khi so số dòng

### 2.1. Nguồn giao dịch: không mặc định chỉ thêm mới

Ví dụ hạt cần lấy là một khoản mục hóa đơn đã hạch toán trong một hệ thống nguồn. Khóa có thể cần cả hệ thống, đơn vị tổ chức, năm hoặc loại chứng từ, số chứng từ và số dòng, tùy đối tượng thực tế. Không áp một khóa hóa đơn tự thiết kế cho journal item hoặc mọi nghiệp vụ SAP.

Trong nguồn giao dịch, cần trả lời riêng:

1. Một dòng là sự kiện mới, trạng thái hiện hành của khoản mục, snapshot cuối ngày hay bản tin thay đổi?
2. Amount là số đầy đủ của trạng thái mới, số chênh lệch hay số đã tổng hợp?
3. Chứng từ hủy tạo dòng âm riêng, thay trạng thái hay làm thay đổi một bản ghi đang có?
4. Phạm vi gồm bản nháp, đã hạch toán, đã hủy hay chỉ một số trạng thái?
5. Một lần tải lại cùng khóa phải thay thế, bỏ qua hay cộng thêm? Câu trả lời tùy ngữ nghĩa nguồn và đích.

Phân loại là giao dịch chỉ giúp xác định vai trò. Nó không cho phép nối mọi bản tin vào cuối bảng rồi `SUM` tất cả. Bài này không thay thế thiết kế initial/delta; hồ sơ chọn nguồn phải chuyển tiếp những câu hỏi đó cho bước thiết kế luồng.

### 2.2. Dữ liệu chủ: khóa phụ thuộc cấp quản lý

Một mã sản phẩm giống nhau ở hai hệ thống không chắc cùng một thực thể. Một số thuộc tính được quản lý toàn cục, số khác theo sales area, plant, company code hoặc cấp tổ chức riêng. Khóa đúng phải theo hạt của **nguồn thuộc tính cụ thể**, không suy từ màn hình hiển thị.

Ví dụ: nguồn chung của sản phẩm có thể có một dòng cho mã sản phẩm, nhưng nguồn theo plant có nhiều dòng cho cùng mã. Nếu chọn nguồn theo plant để lấy tên chung rồi bỏ plant khỏi điều kiện nối, một dòng giao dịch có thể nhận nhiều bản khớp.

Quy tắc cần kiểm chứng:

```text
Tại cùng một ngữ cảnh báo cáo:
  Một khóa dòng giao dịch -> tối đa một bộ thuộc tính được chọn.

Với nguồn thuộc tính bắt buộc:
  Khớp 0 bộ -> ngoại lệ thiếu master cần xử lý.
  Khớp 1 bộ -> đủ điều kiện bổ sung thuộc tính.
  Khớp >1 bộ -> lỗi khóa/hạt/hiệu lực; không tự chọn dòng bất kỳ.
```

Đây là quy tắc của hợp đồng ví dụ, không phải tuyên bố rằng mọi quan hệ nghiệp vụ đều phải một–một. Nếu một khoản mục thực sự được phân bổ cho nhiều nhóm, phải có mô hình phân bổ với hệ số và quy tắc bảo toàn tiền; không gọi bản nhân dòng là “master nhiều giá trị” rồi cộng nguyên số tiền ở mọi nhánh.

### 2.3. Text và hierarchy cần nguồn, khóa và vòng đời riêng

Văn bản thường có khóa gồm mã đối tượng và ngôn ngữ; có thể còn hiệu lực thời gian hoặc cấp tổ chức. Không nối mọi dòng text rồi mong engine tự chọn đúng ngôn ngữ. Trong Datasphere, text entity được dùng để cung cấp văn bản theo ngôn ngữ cho các thực thể liên quan [3].

Phân cấp có thể cần định danh cây, phiên bản, ngày hiệu lực, nút cha/con và các text của nút. Nếu yêu cầu là phân tích theo cây quản trị đã duyệt tại ngày chốt, danh sách `ProductGroup` hiện tại chưa đủ. Cần quyết định nguồn cây và phạm vi hỗ trợ trước khi nhận yêu cầu drill-down nhiều cấp.

**Cần phân biệt:** một sản phẩm có thuộc tính `GroupID=R` là quan hệ phân loại trong fixture dưới đây; fixture không tự tạo ra một hierarchy SAP. Muốn có cây R nằm dưới một vùng hoặc khối kinh doanh phải bổ sung hợp đồng phân cấp riêng.

## 3. Lập danh mục nguồn trước khi thiết kế luồng

### 3.1. Ghi quyết định theo tổ hợp, không ghi một tên view trống ngữ cảnh

Một dòng danh mục nên là tổ hợp:

```text
Hệ thống và edition/release
+ Đối tượng/nguồn cụ thể và phiên bản
+ Vai trò: giao dịch / thuộc tính / text / hierarchy
+ Hạt, khóa, đơn vị và hiệu lực
+ Giao diện được hỗ trợ, consumer và chế độ tải cần dùng
+ Phạm vi quyền, bộ lọc và bằng chứng kiểm chứng
```

Tài liệu “Data Extraction for Analytics” của S/4HANA liệt kê nguồn theo phân loại và kiểu trích xuất; supported capabilities giúp chọn mục đích sử dụng. Tuy nhiên, một nguồn có phân loại phù hợp chưa chứng minh đường đọc của dự án đã được hỗ trợ hay delta đáp ứng đủ thay đổi cần bắt [4], [5].

Trong triển khai thật, giữ định danh chính xác của nguồn đã chọn và bằng chứng trên hệ thống cùng tài liệu tương ứng release. Nếu mới kiểm chứng vai trò bằng fixture, ghi đúng “đã duyệt hợp đồng ngữ nghĩa”, không ghi “đã chạy SAP thành công”.

### 3.2. Mẫu danh mục có thể bàn giao

| Vai trò | Hạt và khóa phải xác nhận | Bộ trường tối thiểu theo yêu cầu | Kiểm chứng ưu tiên |
| --- | --- | --- | --- |
| F: phát sinh hóa đơn | Một dòng nghiệp vụ có khóa đầy đủ | Khóa, product reference, ngày được chọn, trạng thái, signed amount và currency | Đủ dòng, đúng dấu, đúng trạng thái và tổng theo tiền |
| M: thuộc tính sản phẩm | Một đối tượng/cấp tổ chức/phiên hiệu lực | Khóa tham chiếu, group ID, hiệu lực, trạng thái sử dụng | Khớp duy nhất tại ngày đã chọn; không lẫn hệ thống |
| X: văn bản sản phẩm | Một khóa đối tượng/ngôn ngữ/phiên hiệu lực nếu có | Khóa, language, text; quy tắc fallback được duyệt | Đổi ngôn ngữ không đổi tập khóa hoặc tổng |
| H: cây phân tích nếu cần | Một quan hệ nút trong cây/phiên được chọn | Directory/cây, node, parent, hiệu lực; text liên quan | Không nhân tiền; đúng cây và quyền truy cập |

Không trích xuất rộng tất cả trường master “để dành”. Tên cá nhân, địa chỉ hoặc thông tin liên hệ có thể không cần cho KPI. Phạm vi đọc, lưu, export và chia sẻ phải phù hợp mục đích và quyền của người dùng. Quyền dịch vụ trích xuất không được suy từ quyền mở ứng dụng của một người thử.

### 3.3. Hỏi về thay đổi của từng nguồn

| Thay đổi ở nguồn | Có giao dịch mới không? | Đích cần làm gì theo hợp đồng? |
| --- | --- | --- |
| Thêm hóa đơn hợp lệ | Có một khoản mục mới trong ví dụ | Nhận khóa và amount mới đúng một lần |
| Sửa trạng thái/số tiền của khoản mục theo nghiệp vụ | Không nhất thiết là khóa mới | Áp đúng ngữ nghĩa thay đổi, lưu bằng chứng và đối chiếu lại |
| Đổi nhóm của sản phẩm | Không tự sinh hóa đơn | Cập nhật master; tái phân loại nếu chính sách yêu cầu |
| Sửa tên tiếng Việt | Không | Cập nhật text; số tiền và group ID không tự thay đổi |
| Gắn cờ không sử dụng sản phẩm | Không | Không mặc định xóa mọi phát sinh lịch sử tham chiếu sản phẩm |
| Thay cây quản trị | Không | Chọn đúng phiên bản cây; kiểm tác động phân bổ/drill-down |

Không giả định luồng delta giao dịch sẽ tự phát một bản tin khi một text hoặc thuộc tính nằm ở nguồn khác bị sửa. Phải kiểm chứng phạm vi bắt thay đổi của chính extractor/giao diện đã chọn. Nếu mô hình vật chất hóa bảng đã nối sẵn, đổi master có thể làm các dòng kết quả cần được tính lại dù bảng giao dịch không đổi.

## 4. Ví dụ hoàn chỉnh: 400 EUR không đủ chứng minh đã chọn đúng nguồn

### 4.1. Phạm vi và hợp đồng mẫu

Một nhóm xây báo cáo phát sinh hóa đơn thuần theo nhóm sản phẩm và ngôn ngữ hiển thị. Nguồn dự kiến là hai hệ thống SAP S/4HANA Cloud Private Edition trong cảnh quan dự án. Edition và release triển khai cụ thể phải được ghi vào danh mục thật trước khi chọn giao diện; **bộ dữ liệu này chỉ kiểm chứng ngữ nghĩa, không xác nhận một tên CDS hay kết nối có sẵn**.

Các tên `F_ITEM`, `M_PRODUCT_GROUP`, `X_PRODUCT_TEXT` dưới đây là bảng logic học tập. Mã nhóm, trạng thái, snapshot và cột đều do ví dụ định nghĩa, không phải tên trường hay trạng thái chuẩn SAP.

```text
Contract: SOURCE-ROLES-V1
Fact snapshot: F1; master snapshot: M1; text snapshot: X1
Phạm vi: các dòng trong bảng F1, đã hạch toán, tháng 01/2027
Measure: NetBillingEUR = SUM(SignedAmountEUR)
Tiền: tất cả amount đã có căn cứ EUR của hợp đồng, không quy đổi trong bài
Khóa fact: (SourceSystem, Company, FiscalYear, Document, Item)
Product reference: (SourceSystem, Product)
Chính sách lịch sử: chọn nhóm có hiệu lực tại PostingDate của từng dòng
Khoảng hiệu lực của fixture: [ValidFrom, ValidToExclusive)
Text: VI; nếu thiếu thì giữ khóa và nhãn kỹ thuật, ghi thiếu text
Quyền thử U_ALL: cả E1/1000 và E2/2000
Quyền thử U_E1: chỉ E1/1000; không cho xem tổng rộng hơn bằng cách giấu chi tiết
```

Mỗi snapshot có định danh và manifest được giữ lại. Trường `PostingDate` có nghĩa ngày nghiệp vụ trong fixture; nó không phải thời điểm hệ thống nhận master. Quy ước nửa kín là thiết kế bảng mẫu: khi ánh xạ nguồn SAP có ngày cuối bao gồm, phải chuyển biên có kiểm soát, không chép nguyên phép so sánh vào mọi nguồn.

### 4.2. Tám dòng giao dịch F1

Mọi dòng có `FiscalYear=2027`, `Currency=EUR`, `Status=POSTED`. Amount có dấu đã phản ánh chính sách chứng từ của fixture. Các mã T01–T08 là nhãn đọc, không thay thế khóa đầy đủ.

| Nhãn | SourceSystem | Company | Document/Item | PostingDate | Product | SignedAmountEUR |
| --- | --- | --- | --- | --- | --- | --- |
| T01 | E1 | 1000 | D100/10 | 2027-01-10 | P10 | 100.00 |
| T02 | E1 | 1000 | D100/20 | 2027-01-10 | P20 | 60.00 |
| T03 | E1 | 1000 | D101/10 | 2027-01-20 | P10 | 140.00 |
| T04 | E1 | 1000 | R101/10 | 2027-01-21 | P10 | -20.00 |
| T05 | E1 | 1000 | D102/10 | 2027-01-25 | P30 | 40.00 |
| T06 | E2 | 2000 | D100/10 | 2027-01-15 | P10 | 80.00 |
| T07 | E1 | 1000 | D103/10 | 2027-01-26 | P20 | 30.00 |
| T08 | E1 | 1000 | R103/10 | 2027-01-27 | P20 | -30.00 |

Các điểm kiểm soát ban đầu:

```text
F1: 8 dòng vật lý; 8 khóa phân biệt
Tổng dương: 450.00 EUR
Tổng âm:   -50.00 EUR
Tổng thuần: 400.00 EUR
E1/1000: 7 dòng, 320.00 EUR
E2/2000: 1 dòng,  80.00 EUR
```

`D100/10` xuất hiện ở hai hệ thống. Nếu dùng riêng số chứng từ và số dòng làm khóa, T01/T06 có thể bị cập nhật đè. T07/T08 cộng bằng 0 nhưng là hai dòng cần truy vết. Bỏ cả hai vẫn ra 400 EUR, vì vậy tổng đúng không đủ.

### 4.3. Thuộc tính chủ M1 có hiệu lực thời gian

M1 có năm dòng phiên bản nhưng chỉ bốn product reference. Tên nhóm: R = Bán lẻ; W = Bán buôn; S = Dịch vụ; X = Xuất khẩu.

| SourceSystem | Product | ValidFrom | ValidToExclusive | GroupID |
| --- | --- | --- | --- | --- |
| E1 | P10 | 2027-01-01 | 2027-01-16 | R |
| E1 | P10 | 2027-01-16 | 2028-01-01 | W |
| E1 | P20 | 2027-01-01 | 2028-01-01 | R |
| E1 | P30 | 2027-01-01 | 2028-01-01 | S |
| E2 | P10 | 2027-01-01 | 2028-01-01 | X |

M1 không có amount. Việc P10 đổi nhóm vào 16/01 không làm phát sinh một hóa đơn. Với chính sách theo ngày từng giao dịch, T01 thuộc R, T03/T04 thuộc W; T06 phải nhận nhóm của E2 là X.

Có ba lựa chọn khác nhau cần đặt tên rõ:

- **Theo ngày nghiệp vụ của dòng:** dùng PostingDate của từng dòng để tra phiên master. Đây là chính sách chính của ví dụ.
- **Theo cơ cấu tại ngày tham chiếu chung:** dùng một ngày như 31/01/2027 cho mọi dòng. Đây là góc nhìn hiện tại hóa trong ví dụ.
- **Theo thuộc tính đã đóng băng cùng bản báo cáo:** dùng snapshot/phiên lịch sử đã lưu, phục vụ tái hiện bản công bố.

Một biến key date chung của công cụ phân tích không tự động bằng phép tra theo ngày khác nhau ở từng fact. Trong Datasphere hoặc BW/4HANA, phải đối chiếu cách chọn ngày của dimension/query với yêu cầu thật; nếu cần per-row mà tính năng đang dùng chỉ theo ngày tham chiếu chung, phải thiết kế lớp xử lý phù hợp và kiểm chứng [6], [7].

### 4.4. Văn bản X1 có hai ngôn ngữ

X1 có tám dòng, một dòng cho mỗi cặp `(SourceSystem, Product, Language)` của bốn product reference. Fixture này không làm text phụ thuộc thời gian.

| SourceSystem | Product | Text VI | Text EN |
| --- | --- | --- | --- |
| E1 | P10 | Bộ linh kiện A | Component Kit A |
| E1 | P20 | Bộ linh kiện B | Component Kit B |
| E1 | P30 | Dịch vụ lắp đặt | Installation Service |
| E2 | P10 | Bộ xuất khẩu C | Export Kit C |

Bảng trên trình bày gọn hai cột để đọc. Khi trích xuất vào X1 dạng dài, mỗi ngôn ngữ là một dòng với cột `Language`; không nhầm bốn dòng hiển thị với tám bản ghi vật lý của nguồn text.

Đổi `VI` sang `EN` chỉ thay tên. Khóa, amount và group ID phải giữ nguyên với cùng F1/M1. Nếu một bản ghi EN bị thiếu, hợp đồng cho phép nhãn kỹ thuật và cờ thiếu text, không cho xóa khoản mục khỏi tổng.

### 4.5. Kết quả đúng của hai chính sách phân loại

| Nhóm | Theo PostingDate từng dòng, F1/M1 | Theo master tại 31/01, F1/M1 | Chênh hiện tại trừ lịch sử |
| --- | --- | --- | --- |
| R | 160.00 | 60.00 | -100.00 |
| W | 120.00 | 220.00 | +100.00 |
| S | 40.00 | 40.00 | 0.00 |
| X | 80.00 | 80.00 | 0.00 |
| Tổng | 400.00 | 400.00 | 0.00 |

Phần 100 EUR chuyển R→W là T01. T03/T04 đã thuộc W theo cả hai cách; T07/T08 thuộc R và triệt tiêu. Không có giao dịch mới, không có tỷ giá mới, không có thay đổi tổng.

Hai bảng có thể cùng đúng nếu gắn nhãn đúng câu hỏi. Nhưng nếu báo cáo yêu cầu “nhóm tại ngày ghi sổ”, cấu hình ngày chung 31/01 là sai ngữ nghĩa dù tổng 400 khớp. Không sửa bằng một bút toán 100 EUR; phải sửa lựa chọn phiên thuộc tính hoặc đổi yêu cầu được phê duyệt.

### 4.6. Bốn quyết định thiết kế và lý do

1. **Tách F/M/X trong danh mục và staging.** Điều này cho phép biết thay đổi phát sinh từ chứng từ hay từ ngữ nghĩa. Một bản text đổi tên không bắt hệ thống tạo lại giao dịch hoặc cộng amount lần nữa.
2. **Giữ SourceSystem trong reference.** P10 ở E1 và E2 là hai đối tượng khác nhau trong hợp đồng. Bỏ hệ thống có thể phân loại nhầm ngay cả khi tên mã giống nhau.
3. **Chọn nhóm trước, chọn text sau với điều kiện duy nhất.** Nhiều phiên master và nhiều ngôn ngữ là hợp lệ ở nguồn, nhưng không được làm một dòng fact thành nhiều dòng tiền ở đầu ra.
4. **Giữ fact không khớp và phân loại ngoại lệ.** Thiếu master không làm giao dịch biến mất. Tổng phát sinh có thể còn đúng trong khi phân tích theo nhóm chưa được chứng nhận đầy đủ; hai mức chất lượng phải được ghi riêng.

### 4.7. Hồ sơ nghiệm thu đầu-cuối

Sản phẩm bàn giao `SOURCE-ROLES-CHECK-01` gồm danh mục F/M/X, hợp đồng SOURCE-ROLES-V1, manifest F1/M1/X1, bảng đối chiếu theo khóa và bảng quyết định dưới đây. Các quan sát là **mô phỏng trên dữ liệu học tập**, không phải kết quả đã chạy trên tenant SAP.

| Cổng | Given — điều kiện | When — thao tác | Then — đầu ra bắt buộc và quyết định mẫu |
| --- | --- | --- | --- |
| G1: phát sinh | U_ALL đọc đúng F1 | Tính tổng và tập khóa trước bổ sung master | 8/8 khóa, +450/-50, thuần 400 EUR; đủ bằng chứng fixture phát sinh |
| G2: nhóm lịch sử | M1 đủ năm phiên, dùng PostingDate | Bổ sung thuộc tính và đối chiếu từng dòng | Vẫn 8/8 khóa, 400; R160/W120/S40/X80; PASS hợp đồng lịch sử |
| G3: ngôn ngữ | X1 có đủ VI/EN | Đổi VI→EN, xuất chi tiết | Vẫn đúng tám khóa/400 và cùng GroupID; chỉ text thay đổi |
| G4: khác câu hỏi | Cùng F1/M1 nhưng key date chung 31/01 | So với báo cáo lịch sử | R60/W220/S40/X80; FAIL nếu vẫn mang nhãn theo PostingDate, không phải lỗi tổng |
| G4-R: sửa chính sách ngày | Giữ F1/M1 và nhãn báo cáo lịch sử | Đổi phép tra nhóm về PostingDate từng dòng, chạy lại G2/G3 | T01 trở về R100, T03/T04 vẫn W120; tổng nhóm R160/W120/S40/X80, tám khóa/400; PASS phạm vi retest |
| G5: master đến muộn | Ca riêng M0 thiếu E1/P30 | Bổ sung thuộc tính bằng left join đã kiểm soát | T05 còn 40 EUR ở nhóm thiếu master; tổng fact 400 nhưng chưa ký phân nhóm đầy đủ |
| G5-R: sửa đúng | Nhận đủ M1, giữ nguyên F1 | Chạy lại G5 | T05 vào S40, đủ bốn nhóm; fact không thêm dòng, tổng vẫn 400 |
| G6: quyền | U_E1 chỉ được E1/1000 | Xem tổng, drill và export | 7 khóa/320 EUR; lịch sử R160/W120/S40; không trả T06 hoặc tổng 400 |
| G7: toàn vẹn | Ca riêng bỏ T07/T08 | So tổng rồi so tập khóa | Tổng vẫn 400 nhưng chỉ 6 khóa; FAIL, khôi phục đủ dòng trước bàn giao |

Ca G5 không được ghi “PASS toàn bộ báo cáo” chỉ vì vẫn thấy 400. Có thể ký phần bảo toàn fact và đồng thời đánh dấu chiều nhóm chưa đầy đủ. Nếu nhóm là điều kiện bắt buộc để công bố KPI chính thức, chặn công bố cho tới G5-R. Nếu hệ thống đích không cho phép unknown member theo thiết kế, vẫn giữ dữ liệu staging và báo lỗi có khóa; không bỏ dòng rồi công bố tổng nhỏ hơn.

**Phiếu kết luận mẫu đã điền:** với các quan sát mô phỏng G1/G2/G3/G6 chuẩn, người kiểm thử ghi tám khóa và 400 EUR cho U_ALL, bảy khóa và 320 EUR cho U_E1, đủ nhóm lịch sử và không đổi tiền khi đổi ngôn ngữ. Các nhánh cố ý gây lỗi G4/G5/G7 không được gộp vào lần chạy chuẩn. G4 được đóng sau G4-R; G5 được đóng sau G5-R; G7 chỉ đóng khi khôi phục T07/T08 và chạy lại đối chiếu đủ tám khóa, tổng dương 450, âm -50. Không chỉ đánh dấu “đã sửa” dựa trên tổng 400 còn nguyên.

**Điều kiện bàn giao có phạm vi:** người phụ trách nghiệp vụ xác nhận vai trò nguồn và chính sách ngày; người phát triển xác nhận khóa, biên hiệu lực, ngôn ngữ và hành vi thiếu master; người kiểm thử lưu bảng theo khóa cùng quan sát trước/sau sửa. Đây là phân công học tập, không phải tên role SAP chuẩn. Phiếu chỉ đạt phần hợp đồng ngữ nghĩa của F1/M1/X1 đã thử; chưa xác nhận giao diện trích xuất, tải delta, hiệu năng hay runtime SAP khi chưa có bằng chứng môi trường. Trước công bố thật, bổ sung edition/release, nguồn cụ thể, đường đọc, danh tính thực thi và phiên query/model tương ứng.

## 5. Luồng xử lý không làm lẫn vai trò nguồn

```mermaid
flowchart LR
    A["Nguồn giao dịch F"] --> B["Kiểm khóa, dấu, amount và currency"]
    C["Nguồn thuộc tính M"] --> D["Kiểm khóa, hiệu lực và bản trùng"]
    E["Nguồn văn bản X"] --> F["Chọn ngôn ngữ và fallback"]
    B --> G["Chốt fact snapshot"]
    D --> H["Tra thuộc tính theo chính sách ngày"]
    G --> H
    H --> I["Kiểm 0, 1 hoặc nhiều bản khớp"]
    I --> J["Bổ sung nhãn, không nhân tiền"]
    F --> J
    J --> K["Đối chiếu khóa, dòng và tổng nhóm"]
    K --> L["Công bố đúng quyền hoặc chặn kèm lý do"]
```

### 5.1. Chốt số nền trước khi nối

Từ F1, lưu bộ kiểm soát 8 khóa, tổng dương/âm/thuần và subtotal theo hệ thống. Không dùng bảng đã nối master làm nguồn duy nhất để xác định “ban đầu có bao nhiêu giao dịch”. Nếu phép nối đã làm mất T05, cách đó không còn thấy khoản 40 bị mất.

Cũng không dùng `COUNT(DISTINCT key)` để tự chứng nhận sau join. Một kết quả có 16 dòng và tám khóa phân biệt vẫn có thể cộng amount thành 800. Cần cả số dòng vật lý và số khóa ở hạt đầu ra.

### 5.2. Kiểm cardinality thực tế trước khi gắn semantic relationship

Mã giả dưới đây biểu diễn logic, không phải script dùng ngay cho CDS, Datasphere hoặc BW:

```text
for mỗi fact đã qua kiểm tra và nằm trong quyền:
    candidates = master có cùng SourceSystem/Product
                 và ngày tra thuộc [ValidFrom, ValidToExclusive)

    nếu số candidates > 1:
        ghi lỗi AMBIGUOUS_MASTER, chặn chứng nhận phân nhóm
        không chọn MIN(GroupID), MAX(GroupID) hoặc dòng đầu tiên
    nếu số candidates == 0:
        giữ fact, ghi nhóm thiếu master theo hợp đồng
    nếu số candidates == 1:
        gắn GroupID đã chọn

    chọn tối đa một text đúng reference và Language
    nếu thiếu text: giữ fact và dùng fallback được duyệt

sau xử lý:
    so tập khóa, count vật lý, count khóa và các tổng với fact nền
    so từng GroupID và từng amount, không chỉ tổng toàn cục
```

Cardinality khai báo cho association không làm sạch dữ liệu trùng hay sửa điều kiện khóa sai. Thử dữ liệu thực và ca lỗi chủ động, sau đó mới xác nhận quan hệ phù hợp mô hình. Cách optimizer thực hiện quan hệ có thể khác theo engine; bằng chứng nghiệp vụ là đầu ra được bảo toàn, không chỉ sơ đồ đẹp.

### 5.3. Theo dõi độ mới của ba nguồn riêng

Một nhãn “đã cập nhật 09:00” không cho biết F, M và X đều nhất quán. Hồ sơ phiên công bố nên chỉ rõ fact snapshot nào kết hợp với master/text snapshot nào và tại sao chấp nhận tổ hợp đó.

Ví dụ M0 thiếu E1/P30 nhưng F1 đã có T05: giữ tổng 400 và gắn 40 vào ngoại lệ. Khi M1 đến, chạy lại phân nhóm mà không nạp thêm T05. Nếu bảng fact đích bỗng tăng 40 sau khi chỉ cập nhật master, thiết kế đã lẫn vai trò hoặc replay sai.

Không phải mọi trường hợp cần tải ba nguồn cùng một thời điểm vật lý. Yêu cầu là ngữ cảnh công bố có thể giải thích và kiểm chứng được. Nếu cần tái hiện lịch sử thì giữ snapshot hoặc lịch sử đầy đủ, không chỉ nhãn giờ lần gần nhất.

### 5.4. Phân biệt ngừng sử dụng, xóa và thay đổi lịch sử

Giả sử sau 28/01, E1/P20 được đánh dấu ngừng sử dụng cho giao dịch mới. Điều đó không tự hủy T02/T07/T08 đã hạch toán. Nếu lọc `Active=true` ở master rồi inner join vào F1, ba dòng biến mất và tổng giảm từ 400 xuống 340 EUR.

Hành vi đúng tùy hợp đồng báo cáo, nhưng không được âm thầm biến tiêu chí tạo giao dịch mới thành điều kiện xóa lịch sử. Nếu người dùng thực sự yêu cầu “doanh thu lịch sử của danh mục đang hoạt động”, đó là measure/phạm vi có tên khác, phải cho thấy bộ lọc và tập dòng bị loại.

Xóa vật lý một bản master, đổi cờ xóa, kết thúc hiệu lực và sửa tên là các sự kiện khác nhau. Không tự quy chúng thành một loại “delete transaction”. Cần đọc semantics của nguồn đã chọn và thử riêng.

## 6. Ánh xạ sang SAP mà không đánh đồng nguồn với mô hình tiêu thụ

### 6.1. SAP S/4HANA và CDS

Nguồn giao dịch, thuộc tính và text có thể được cung cấp qua các CDS khác nhau. Bước chọn nguồn phải kiểm tra data category, supported capabilities, trạng thái phát hành, khóa và trường nguồn thực tế. Annotation mô tả vai trò không đủ để suy mọi consumer có thể gọi hoặc mọi thay đổi đều có delta.

Với từng nguồn đã chọn, ghi riêng:

- Edition/release và mục đích được hỗ trợ.
- Giao diện trích xuất và công cụ đích dự kiến.
- Full/delta và loại thay đổi được cam kết.
- Điều kiện chọn dữ liệu, quyền kỹ thuật và ngữ nghĩa field.
- Có/không hỗ trợ lịch sử thuộc tính, ngôn ngữ và hierarchy cần dùng.

Không hướng dẫn sửa annotation của view SAP chuẩn để biến một nguồn không hỗ trợ thành extractor. Nếu nguồn chính không có khả năng cần thiết, quay lại đánh giá phương án được hỗ trợ với người phụ trách, thay vì gọi thẳng một đường đọc không được công bố.

### 6.2. SAP Datasphere

Fact chứa measure cần phân tích; dimension bổ sung thuộc tính phân loại; text cung cấp mô tả theo ngôn ngữ; hierarchy cung cấp đường drill [3]. Cách đặt semantic usage phải phản ánh đúng dữ liệu và yêu cầu, không phải chỉ chọn biểu tượng tương ứng.

Với ví dụ, có thể thiết kế lớp chuẩn hóa giao dịch và lớp thuộc tính/text riêng rồi nối/association theo khả năng mô hình được dùng. Cần kiểm chứng đặc biệt:

1. Khóa liên hệ có đủ SourceSystem và cấp tổ chức không?
2. Cơ chế time-dependency áp ngày tham chiếu nào? Có đúng per-row hay chỉ một ngày chung?
3. Ngôn ngữ chọn ở đâu và fallback tác động thế nào?
4. Với mô hình vật chất hóa, sửa master có kích hoạt tái tính các dòng bị ảnh hưởng không?
5. Analytic model và SAC có nhận đúng khóa, nhãn và quyền không?

Semantic types Business Date và reference date variable hỗ trợ diễn đạt ngữ cảnh thời gian trong Datasphere, nhưng không thay thiết kế quy tắc ngày [6], [7]. Không hứa một cú bật time-dependency sẽ tự khôi phục lịch sử mà nguồn chưa từng lưu.

### 6.3. SAP BW/4HANA

Master data có thể được mô hình thành thuộc tính, text và hierarchy của InfoObject; có cơ chế time-dependent theo thiết kế characteristic. Cần chọn key date và kiểm tra cách consumer đọc thuộc tính để không nhầm “thuộc tính hiện tại” với “thuộc tính tại ngày giao dịch” [1], [2].

Không mặc định mọi đường truy cập master đều hỗ trợ cùng cơ chế. Chẳng hạn tài liệu “Editing the Properties of Master Data/Texts” trong bộ hướng dẫn BW/4HANA 2023 SPS00 được dẫn ở [8] nêu hạn chế key date-based access tới time-dependent master khi dùng Open ODS view. Đó là cảnh báo cho đường virtual trong phạm vi tài liệu ấy, không phải tuyên bố rằng InfoObject không có master phụ thuộc thời gian. Phải đọc đúng loại mô hình và release triển khai, không lấy tính năng của InfoObject để hứa cho một đường virtual khác.

Ở bước này, kết quả cần bàn giao là nguồn nào mang số, nguồn nào mang nghĩa, khóa/ngày nào nối chúng và bằng chứng nào còn phải có. Không cần thiết kế lại toàn bộ kho hoặc dạy lại mọi loại đối tượng BW.

### 6.4. SAP Analytics Cloud và sản phẩm dữ liệu

Khi người dùng đổi ngôn ngữ, đổi key date hoặc đổi nhóm phân tích, cần biết đó là thay nhãn, thay góc nhìn thuộc tính hay thay tập giao dịch. Một story có tổng đúng nhưng lịch sử bị hiện tại hóa vẫn có thể dẫn tới kết luận kinh doanh sai.

Nếu đóng gói dữ liệu thành một sản phẩm dùng lại, công bố cả điều kiện liên kết và chính sách thời gian của master. Người tiêu thụ không nên phải đoán mã P10 có là toàn cục hay chỉ duy nhất trong một nguồn. Việc một danh mục/sản phẩm dữ liệu nhìn thấy được không thay thế kiểm tra quyền tiêu thụ và ngữ nghĩa phiên công bố.

## 7. Các ca sai lệch độc lập cần đưa vào nghiệm thu

Mỗi ca sau bắt đầu lại từ F1/M1/X1 chuẩn, trừ khi ghi rõ thay đổi. **Không cộng các sai lệch của các ca độc lập thành một tổng lỗi chung.**

| Ca | Thay đổi duy nhất | Kết quả phát hiện được | Cách kết luận |
| --- | --- | --- | --- |
| C01 | Chạy chuẩn U_ALL theo PostingDate | 8 khóa, 400 EUR; R160/W120/S40/X80 | Đạt phần fixture |
| C02 | Dùng master tại 31/01 cho mọi dòng | 8 khóa, 400; R60/W220/S40/X80 | Sai nếu yêu cầu nhóm tại ngày dòng |
| C03 | Nối E1/P10 với mọi phiên, bỏ điều kiện ngày | 11 dòng, 8 khóa; tổng 620 EUR | Ba dòng P10/E1 bị nhân; phần cộng thêm thuần 220 |
| C04 | Sau khi chọn nhóm đúng, nối cả VI và EN | 16 dòng, 8 khóa; tổng 800 EUR | Sai điều kiện ngôn ngữ, không chữa bằng chia đôi tổng |
| C05 | M0 thiếu E1/P30; inner join | 7 dòng, tổng 360 EUR | Mất T05; FAIL bảo toàn giao dịch |
| C06 | M0 thiếu E1/P30; left join đúng chính sách | 8 dòng, tổng 400; thiếu master 40 EUR | Tổng fact giữ được, phân nhóm chưa đầy đủ |
| C07 | Text EN của E1/P30 thiếu, chuyển sang EN | Vẫn 8 khóa/400, T05 có fallback và cờ thiếu text | Không xóa T05, không coi thiếu nhãn là thiếu giao dịch |
| C08 | Bỏ SourceSystem khi tra master, vẫn dùng ngày từng dòng | 12 dòng, 8 khóa; tổng 700 EUR | P10 ở hai nguồn khớp chéo; sửa reference |
| C09 | Đọc F1 nhưng bỏ T07/T08 | 6 khóa, tổng vẫn 400 EUR | FAIL tập dòng dù số cuối khớp |
| C10 | Loại P20 vì cờ ngừng sử dụng sau 28/01 | 5 dòng, tổng 340 EUR | Đã đổi phạm vi lịch sử, không được âm thầm áp |
| C11 | Đổi tên VI của E1/P10 trong X1 | 8 khóa/400; group không đổi | Thay text, không thêm giao dịch |
| C12 | Ca M2 riêng: sửa hồi tố E1/P20 thành nhóm O từ 01/01 | Tổng 400; R100/W120/S40/X80/O60 | Tái phân loại theo M2 nếu được duyệt; giữ bản M1 để giải thích |
| C13 | Thêm T09 mới E1/P10 +50 EUR ngày 29/01, khóa mới hợp lệ | 9 khóa/450; W170 theo lịch sử | Thay đổi fact thật, khác với ca chỉ sửa master |
| C14 | Chạy chuẩn với U_E1 | 7 khóa/320; không có nhóm X từ E2 | Không nới quyền để ép tổng 400 |
| C15 | Tại một ngày có hai phiên E1/P10 cùng hiệu lực | Có nhiều candidate cho ít nhất một dòng | Chặn chứng nhận phân nhóm; không chọn tùy ý |
| C16 | Chạy lại đúng F1/M1/X1 bằng cùng contract | Cùng tập khóa, giá trị và bảng nhóm | Không nối thêm tám dòng thành 800 EUR |

Ở ca C08, các dòng T01/T03/T04/T06 đều dùng P10 và mỗi dòng nhận hai master candidate hợp ngày nhưng khác hệ thống. Phần nhân thêm là `100 + 140 - 20 + 80 = 300`, đưa 400 thành 700. Đây là lỗi khóa, không phải tỷ giá.

Ở ca C12, M2 là ca sửa hồi tố được giả lập độc lập, không phải một phần của bản M1. Nếu không có phê duyệt đổi lịch sử, giữ bản đã công bố, đánh dấu ứng viên và giải thích tác động; không lặng lẽ thay mọi biểu đồ quá khứ. C13 không cộng tiếp vào C12 khi tính đáp án.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả hoặc dấu hiệu | Cách sửa có bằng chứng |
| --- | --- | --- |
| Dùng danh mục sản phẩm để kết luận doanh thu đủ | Có mã đang hoạt động nhưng không có tập khoản mục | Chọn nguồn phát sinh và đối chiếu khóa/trạng thái/amount trước |
| Chọn nguồn chỉ theo tên CDS | View xem được nhưng sai mục đích hoặc hạt | Kiểm capability, release, data category và hợp đồng của đường dùng |
| Bỏ hệ thống hoặc cấp tổ chức khỏi khóa master | Cùng mã khớp nhiều đối tượng | Khôi phục đủ reference; chạy C08 và kiểm từng candidate |
| Nối lịch sử master không có điều kiện ngày | 11 dòng/620 thay 8/400 trong C03 | Chốt chính sách ngày, kiểm khoảng hở/chồng và so lại từng dòng |
| Dùng key date chung nhưng gọi là thuộc tính theo ngày giao dịch | Tổng 400 không đổi, nhóm sai 100 | Sửa xử lý ngày hoặc đổi tên/yêu cầu sau phê duyệt |
| Nối mọi ngôn ngữ text | Nhân dòng và tiền thành 800 | Chọn đúng language/fallback trước; kiểm count và tập khóa |
| Inner join để “dọn” master thiếu | Mất 40 EUR mà không có lỗi | Giữ fact staging, quản lý unknown/error và chạy lại khi master đủ |
| Lọc active master vào mọi báo cáo lịch sử | Xóa phát sinh đã hạch toán khỏi phạm vi | Tách chính sách tạo mới khỏi báo cáo lịch sử; công bố bộ lọc nếu thật sự cần |
| Cho rằng delta fact bắt mọi thay đổi master | Nhóm/tên cũ dù không có giao dịch mới | Kiểm thử cập nhật M/X độc lập và cơ chế tái tính đích |
| Gộp text, thuộc tính và hierarchy thành một luồng không rõ khóa | Không biết thay đổi nào làm số hoặc nhóm đổi | Tách danh mục vai trò và lưu phiên liên kết rõ ràng |
| Dùng DISTINCT hoặc chia tổng để chữa nhân dòng | Có thể xóa khoản mục hợp lệ và che nguyên nhân | Sửa khóa/ngày/language; kiểm hạt trước SUM, không sửa tổng sau lỗi |
| Chỉ so tổng thuần | Mất T07/T08 vẫn nhìn đúng 400 | So count vật lý, count khóa, tập khóa, tổng dương/âm và giá trị theo khóa |

## Bài thực hành

Các bài độc lập; dùng F1/M1/X1 và contract SOURCE-ROLES-V1 nếu không nêu khác. Không cần chạy bút toán hay sửa master thật để giải. Tính từ fixture và nêu bằng chứng cần thu khi triển khai.

### Bài 1. Chia yêu cầu thành các nguồn

Một báo cáo cần số tiền hóa đơn theo nhóm sản phẩm tại ngày ghi sổ, tên tiếng Việt và đường drill xuống chứng từ. Hãy liệt kê các vai trò nguồn bắt buộc, khóa liên kết, điều kiện ngày và một thông tin cần xác minh trước khi chốt giao diện trích xuất. Có cần nguồn hierarchy nếu chỉ hiển thị một cột GroupID không?

### Bài 2. Cùng tổng nhưng sai câu hỏi

Báo cáo A trả R160/W120/S40/X80; báo cáo B trả R60/W220/S40/X80. Cả hai có đủ tám khóa và 400 EUR. Xác định dòng giải thích chênh lệch, chính sách của mỗi báo cáo và điều kiện để ký báo cáo yêu cầu nhóm theo PostingDate.

### Bài 3. Master đến sau giao dịch

Một run chỉ có M0 thiếu E1/P30. Kết quả P gồm bảy khóa/360 EUR. Kết quả Q gồm tám khóa/400 EUR nhưng 40 ở nhóm thiếu master. So mức độ đúng của hai kết quả; nêu kết quả khi nhận M1 và viết một điều kiện Given–When–Then không làm phát sinh giao dịch mới.

### Bài 4. Text và khóa nguồn

Hai kiểm thử độc lập trả về:

- K1: sau chọn nhóm đúng, nối cả VI và EN nên có 16 dòng/800 EUR.
- K2: nối nhóm theo PostingDate nhưng bỏ SourceSystem nên có 12 dòng/700 EUR.

Giải thích phần tiền cộng thêm của mỗi ca, nêu điều kiện nối cần sửa và lý do không dùng `SUM(DISTINCT SignedAmountEUR)` hoặc chia tổng làm cách sửa.

### Bài 5. Thay đổi master khác thay đổi fact

Ca A chỉ đổi tên VI của E1/P10. Ca B chỉ dùng M2 sửa hồi tố E1/P20 sang nhóm O từ 01/01. Ca C chỉ thêm T09 mới +50 EUR, E1/1000/P10 ngày 29/01, khóa hóa đơn mới hợp lệ. Nêu số khóa fact, tổng và bảng nhóm cần kỳ vọng cho từng ca. Những ca nào có thể cần cập nhật báo cáo dù delta giao dịch không có bản tin mới?

### Bài 6. Quyền và giao dịch triệt tiêu

U_E1 được xem E1/1000. Một export có tổng 320 EUR nhưng chỉ có năm khóa do bỏ T07/T08. Một export khác có đủ tám khóa và tổng 400, rồi giấu T06 trên giao diện. Có kết quả nào đạt không? Nêu tập khóa/số dòng/tổng đúng và một tiêu chí từ chối.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Cần F phát sinh ở hạt khoản mục; M thuộc tính nhóm có hiệu lực; X text theo VI. Giữ khóa fact đủ hệ thống/công ty/năm/chứng từ/dòng của fixture; nối M/X bằng SourceSystem và Product, thêm PostingDate vào điều kiện hiệu lực của M và language VI cho X. Cần xác minh nguồn cụ thể được hỗ trợ trong edition/release với consumer, interface và full/delta cần dùng. Không bắt buộc H nếu chỉ cần một thuộc tính nhóm; chỉ thêm nguồn cây khi có yêu cầu cấu trúc cha–con/phiên cây thật sự.

**Bài 2.** T01 100 EUR ở R ngày 10/01 nhưng P10/E1 đã sang W tại 31/01. A theo PostingDate, B theo ngày chung cuối tháng. T03/T04 vốn đã ở W nên không giải thích phần chuyển 100. Yêu cầu theo PostingDate chỉ ký A sau khi kiểm đủ tám khóa, amount theo khóa và phiên master; tổng 400 của B không làm nó đạt cùng yêu cầu.

**Bài 3.** P mất T05 và 40 EUR nên sai bảo toàn fact. Q bảo toàn phát sinh nhưng chưa đủ phân nhóm; không ký báo cáo nhóm đầy đủ nếu đó là yêu cầu bắt buộc. Khi M1 đến, Q chuyển 40 từ unknown sang S, tổng 400 và tám khóa không đổi. GWT mẫu: Given F1 cố định và M0 thiếu E1/P30, When nhận đủ M1 rồi làm mới chiều nhóm, Then T05 vẫn chỉ một dòng 40 EUR, thuộc S, đủ tám khóa/400, không tạo bản fact thứ chín.

**Bài 4.** K1 nhân mỗi fact thành hai ngôn ngữ, thêm 400 EUR. K2 nhân bốn dòng P10 ở hai nguồn, thêm `100+140-20+80=300 EUR`. Sửa language/fallback của X và đủ reference của M, không đổi số tiền gốc. Chia tổng chỉ tình cờ che lỗi khi số bản khớp đồng đều; `SUM(DISTINCT amount)` loại theo giá trị tiền chứ không theo khóa nghiệp vụ, có thể loại hai dòng hợp lệ cùng amount trong dữ liệu khác. Phải kiểm chứng lại tám dòng/tám khóa và bảng nhóm đúng.

**Bài 5.** A: tám khóa/400, nhóm R160/W120/S40/X80 giữ nguyên, chỉ nhãn VI đổi. B: tám khóa/400, R100/W120/S40/X80/O60, vì P20 có net60 chuyển nhóm; dùng M2 chỉ sau quyết định hồi tố phù hợp và giữ bằng chứng bản trước. C: chín khóa/450, R160/W170/S40/X80; +50 là fact mới. A/B có thể cần cập nhật report hoặc bảng đã materialize mà không có giao dịch mới; phải kiểm luồng text/master và tái tính đích, không suy delta F bao trùm chúng.

**Bài 6.** Không kết quả nào đạt. Kết quả đầu mất hai dòng triệt tiêu; kết quả sau đọc ngoài quyền và việc giấu giao diện không sửa rò dữ liệu. Đúng là T01/T02/T03/T04/T05/T07/T08, bảy dòng/bảy khóa, +370/-50, thuần 320 EUR, nhóm R160/W120/S40. Tiêu chí: Given U_E1, When mở tổng, drill hoặc export, Then không trả T06, không trả tổng 400 hoặc thông tin E2 ngoài quyền; đồng thời giữ đủ bảy khóa kể cả cặp ±30.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cột số trong master không tự trở thành measure được SUM theo số giao dịch?
2. Phân loại nguồn là “giao dịch” có chứng minh luồng chỉ append và không có update/delete không?
3. Vì sao một ngày tham chiếu chung có thể khác ngày hiệu lực cần tra trên từng fact?
4. Khi thiếu text tiếng Anh của một sản phẩm, có được loại giao dịch của sản phẩm đó khỏi tổng không?
5. Cần giữ gì để giải thích báo cáo thay đổi nhóm sau khi chỉ sửa master?
6. Vì sao cần cả số dòng vật lý lẫn số khóa phân biệt sau join?
7. Đánh dấu sản phẩm ngừng sử dụng có tự động hủy mọi hóa đơn lịch sử không?

<details>
<summary>Mở gợi ý cho bảy câu tự kiểm tra</summary>

1. Số đó có hạt/ngữ nghĩa riêng, như trọng lượng chuẩn; join vào nhiều dòng làm nó lặp lại. Chọn phép tổng hợp theo chỉ tiêu, không theo kiểu dữ liệu số.
2. Không. Phải xác minh source semantics, loại bản tin, trạng thái và cách áp thay đổi ở đích; transaction snapshot và event stream không giống nhau.
3. Ngày chung chọn một trạng thái master cho mọi dòng; per-row chọn phiên khác nhau tùy ngày của dòng. F1 có T01 trước ngày đổi nhóm còn T03 sau ngày đổi.
4. Không theo hợp đồng bài này. Giữ khóa và amount, dùng fallback/cờ thiếu text; chỉ chặn phần công bố nếu yêu cầu nhãn bắt buộc chưa được đáp ứng.
5. Giữ F/M/X snapshot hoặc lịch sử đủ tái tạo, contract/chính sách ngày, quyền, bảng theo khóa và cầu nối nhóm trước/sau. Chỉ giữ giờ refresh cuối không khôi phục được thuộc tính cũ.
6. Số khóa có thể vẫn tám trong khi bản khớp master/text làm số dòng thành 11 hoặc 16 và tiền bị nhân. Ngược lại tổng thuần có thể không đổi khi hai khóa triệt tiêu bị mất.
7. Không. Ngừng dùng cho giao dịch mới khác hủy phát sinh đã hạch toán; cần chính sách lịch sử riêng và bằng chứng nguồn cho mọi hành vi loại dữ liệu.

</details>

## Checklist nghiệm thu chọn nguồn

- [ ] Mỗi yêu cầu được gắn với vai trò giao dịch, thuộc tính, text hoặc hierarchy rõ ràng.
- [ ] Hạt và khóa đầy đủ của mỗi nguồn đã được xác minh, không chỉ đoán từ tên.
- [ ] Giao dịch giữ dấu, trạng thái, amount–currency và tập chứng từ theo hợp đồng.
- [ ] Reference master có đủ hệ thống và cấp tổ chức cần thiết.
- [ ] Chính sách ngày phân loại được đặt tên; không lẫn key date chung với per-row.
- [ ] Hiệu lực master không hở/chồng ở phạm vi bắt buộc hoặc có hành vi ngoại lệ rõ ràng.
- [ ] Text được chọn theo ngôn ngữ và fallback, không nhân hoặc loại fact.
- [ ] Nhu cầu hierarchy có cây/phiên/ngày/quyền riêng nếu thực sự nằm trong yêu cầu.
- [ ] Từng nguồn có bằng chứng edition/release, supported route, consumer và chế độ tải cần dùng.
- [ ] Thay đổi master/text được kiểm độc lập với thay đổi giao dịch.
- [ ] Master đến muộn không làm mất fact hoặc tạo fact mới khi làm giàu lại.
- [ ] Đã kiểm count vật lý, count khóa, tập khóa, tiền từng khóa và tổng dương/âm.
- [ ] Ca cùng tổng nhưng sai nhóm, mất cặp triệt tiêu và trùng ngôn ngữ đều có kết quả mong đợi.
- [ ] Quyền xem tổng, chi tiết, master và export được kiểm bằng danh tính thực thi phù hợp.
- [ ] Snapshot/phiên công bố đủ để tái hiện báo cáo trước thay đổi thuộc tính.
- [ ] Hồ sơ phân biệt kết quả fixture với bằng chứng runtime SAP và phần chưa được chứng nhận.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để xác minh mô hình và khả năng sản phẩm. Chọn đúng phiên bản tài liệu và hệ thống trước khi triển khai. Fixture, mã bảng logic, số tiền và các ca nghiệm thu là nội dung học tập tự thiết kế; không phải dữ liệu hoặc tên extractor được SAP cam kết.

1. [SAP BW/4HANA 2023 SPS08 — Master Data, Data Modeling, mục 3.4.1.1.3](https://help.sap.com/doc/24b2b055b00143c5bb552edff7cc57c4/2023.08/en-US/SAP_BW4HANA_en.pdf#page=97): bối cảnh và thành phần của master data; mục liền sau phân biệt attributes, texts và hierarchies.
2. [SAP BW/4HANA — Master Data Types: Attributes, Texts and Hierarchies](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/4a3b5053502e0451e10000000a421937.html): phân loại và tính phụ thuộc thời gian của thuộc tính.
3. [SAP Datasphere — Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html): vai trò fact, dimension, text và hierarchy trong mô hình tiêu thụ phân tích.
4. [SAP S/4HANA Cloud — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/6a6ff32b25dd473080e6aeddbefecfca.html?version=2608.500): chọn nguồn theo mục đích được hỗ trợ, không chỉ theo tên hoặc bản xem trước.
5. [SAP S/4HANA Cloud — Data Extraction for Analytics](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/30c3635b37484e7486b851a67effc874.html): danh mục nguồn trích xuất và các đặc tính cần kiểm tra theo đối tượng.
6. [SAP Datasphere — Specify Semantic Types for Measures and Attributes](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7272c0e8be34ce782d04304580c0243.html): các semantic type ngày nghiệp vụ dùng trong ngữ cảnh time-dependency.
7. [SAP Datasphere — Create a Reference Date Variable](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a2d060ee364440dab656557ba42c20b4.html): ngày tham chiếu trong analytic model và việc chọn thành viên dimension theo ngày.
8. [SAP BW/4HANA — Editing the Properties of Master Data/Texts](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/2f78886af9ce4d4196dddcff5fedd321.html): thuộc tính master/text và giới hạn truy cập phụ thuộc ngày trong phạm vi Open ODS view được mô tả.
