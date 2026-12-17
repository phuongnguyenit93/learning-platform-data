# Đọc bản đồ lớp dữ liệu trong VDM của nguồn được chọn

> Trọng tâm bài học là giải thích được một chỉ tiêu đi qua những lớp CDS nào, ở đâu thay đổi cấp chi tiết, quy tắc chọn dữ liệu và nghĩa của số tiền. Nguyên tắc cốt lõi: vị trí trong VDM, khả năng sử dụng và kết quả đúng là ba bằng chứng khác nhau; một sơ đồ nhiều hộp hoặc một tổng khớp chưa đủ để chọn nguồn.

## Mục tiêu học tập

- Phân biệt vai trò basic, composite và consumption trong một đường dữ liệu VDM đã xác minh.
- Ghi nhận riêng lớp VDM, grain, khóa, modeling pattern, supported capabilities và release contract của một đối tượng.
- Vẽ bản đồ phụ thuộc từ đầu ra cần bàn giao về nguồn, phân biệt phụ thuộc dữ liệu với association phục vụ tra cứu.
- Đối chiếu tập khóa, số dòng, dấu, tiền tệ và phạm vi quyền tại các ranh giới có biến đổi.
- Lập hồ sơ quyết định chọn điểm tiêu thụ và ghi rõ những nhánh chưa có bằng chứng, không suy quyền trích xuất từ tên view.

## 1. Bắt đầu bằng một nguồn và một câu hỏi có giới hạn

VDM là mô hình dữ liệu ảo được biểu diễn bằng các CDS view trong SAP S/4HANA, cung cấp cách tiếp cận dữ liệu có ngữ nghĩa nghiệp vụ. Nó không phải tên một kho dữ liệu sao chép sẵn. Trong bài này, nhiệm vụ không phải học thuộc toàn bộ CDS của hệ thống mà là đọc **đường dữ liệu của một nguồn đã chọn** để biết có thể tin và dùng nó theo cách nào.

Ví dụ câu hỏi làm việc: “Báo cáo doanh thu thuần đã ghi sổ tháng 11, theo công ty, lấy từ đâu và có truy lại được các dòng góp vào số đó không?” Trước khi tìm view, cần chốt “doanh thu” đang nói đến số ghi sổ FI hay giá trị trên hóa đơn Billing; hai nguồn không tự trở thành tương đương chỉ vì đều có trường Amount.

| Phần cần cố định | Câu trả lời đủ để bắt đầu | Câu trả lời còn thiếu |
|---|---|---|
| Đầu ra | Phát sinh doanh thu thuần theo công ty và kỳ | “Một dashboard tài chính” |
| Hệ nguồn | Hệ, client nếu áp dụng, edition, release và mốc kiểm tra | “S/4HANA mới nhất” |
| Nghĩa nghiệp vụ | Dòng đã ghi sổ thuộc nhóm tài khoản doanh thu, giữ dấu hoàn/đảo | “Các hóa đơn hợp lệ” |
| Thời gian | Posting Date thuộc tháng 11; cutoff cụ thể của bản dữ liệu | “Tháng trước” |
| Đơn vị | Tiền tệ công ty VND, đơn vị đồng hoặc triệu ghi rõ | “Amount” |
| Đường tiêu thụ | Query cho người dùng phân tích hay nguồn đưa sang kho | “Dùng CDS là được” |
| Bằng chứng | Metadata đối tượng, quan hệ đã kiểm tra và mẫu đối chiếu | Chỉ ảnh ô tổng |

Nếu nguồn thực sự là Billing, cần lập hồ sơ khác phù hợp vòng đời Billing và quan hệ sang FI. Không đổi nguồn âm thầm giữa các lớp để buộc số cuối cùng khớp.

## 2. Ba lớp thường gặp và các trục không được nhập làm một

### 2.1. Đọc vai trò lớp theo metadata

Trong mô hình VDM được SAP mô tả, basic view tiếp cận bảng nền và trình bày lại trường theo ngữ nghĩa. Composite view kết hợp các view tái sử dụng thành thực thể phong phú hơn; consumption view phục vụ nhu cầu ứng dụng cụ thể. Các giá trị `#BASIC`, `#COMPOSITE`, `#CONSUMPTION` của `VDM.viewType` giúp nhận diện lớp. Đây là bản đồ khái niệm; phải đọc metadata thực tế, không tự vẽ mọi đường thành đúng ba tầng.

Một composite có thể dùng composite khác; một consumption có thể không có cùng grain với nguồn phía dưới. Nếu sơ đồ thực tế có nhiều tầng, giữ đúng quan hệ và giải thích vai trò từng tầng, không gom những view có tên giống nhau thành một hộp.

### 2.2. Lớp, mục đích mô hình và cách dùng là các cột riêng

| Trục | Trả lời câu hỏi | Không thay thế được |
|---|---|---|
| Lớp VDM | View đứng ở vai trò nào trong mô hình nguồn? | Quyền tái sử dụng |
| Modeling pattern | Ý định mô hình chính của view là gì? | Cấu hình của mọi consumer |
| Supported capabilities | Những tình huống tiêu thụ nào được mô tả là phù hợp? | Kiểm thử số liệu và quyền |
| Release contract/status | Có cam kết ổn định cho tình huống tái sử dụng nào, trạng thái hiện tại ra sao? | Việc đã cấu hình kết nối |
| Grain và khóa | Một dòng đại diện cho gì, nhận diện thế nào? | Ý nghĩa chỉ tiêu |
| Data category/measure semantics | Trường được xử lý theo ngữ nghĩa phân tích nào? | Đủ dữ kiện của một kỳ |
| Đường thực thi và danh tính | Ai lấy dữ liệu bằng cơ chế nào? | Quyền của đường khác |

SAP dùng `ObjectModel.supportedCapabilities` và `ObjectModel.modelingPattern` để mô tả hai đặc tính khác nhau. Một view có thể có nhiều capability nhưng chỉ một modeling pattern. Ví dụ cần phân biệt `ANALYTICAL_QUERY`, `ANALYTICAL_PROVIDER`, `CDS_MODELING_DATA_SOURCE` và `EXTRACTION_DATA_SOURCE`; không thấy capability phù hợp thì ghi khoảng trống cần xác minh, không tự thêm annotation vào hồ sơ như thể nguồn đã có.

Supported capabilities là khuyến nghị về kịch bản tiêu thụ phù hợp, không phải cơ chế tự cấp quyền hoặc thay hợp đồng release. Một cách dùng khác có thể vẫn chạy về kỹ thuật nhưng kém hiệu quả; hồ sơ phải kiểm tính phù hợp và kết quả, không lấy việc “chạy được” làm quyết định tái sử dụng.

### 2.3. Tên giúp tìm kiếm, không phải chứng chỉ

Theo quy ước VDM, `I_` thường dùng cho cả basic và composite interface view, `C_` cho consumption, `P_` cho private. Vì vậy `I_` không đủ để phân biệt basic với composite. Hậu tố gợi ý Query, Cube hoặc Text cũng chỉ hỗ trợ định hướng tra cứu.

Đừng biến quy ước thành suy luận “mọi `C_` đều là analytical query” hoặc “mọi `I_` đều dùng được cho extraction”. Khi tên, tài liệu và metadata không khớp, ghi rõ đối tượng, phiên bản và nguồn bằng chứng; chưa quyết định chỉ bằng tiền tố.

## 3. Thu thập bằng chứng theo đúng quyền và phiên bản

### 3.1. Dùng công cụ phù hợp, không đòi quyền rộng hơn nhiệm vụ

View Browser có thể cung cấp loại view, trường, annotation, supported capabilities và modeling pattern. Thông tin khả dụng và thao tác tùy edition/release cũng như quyền được cấp. Ghi tên kỹ thuật, tên hiển thị và thời điểm lấy bằng chứng; chụp nhãn mô tả mà thiếu định danh kỹ thuật sẽ khó tái lập.

Ở môi trường có quyền phát triển phù hợp, ADT có công cụ xem annotation đang hiệu lực, nguồn lan truyền annotation và Dependency Analyzer cho phụ thuộc SQL. Các kết quả này bổ sung nhau: graph SQL không tự chứng minh điều kiện lọc của người dùng, quyền đọc cuối cùng hoặc công thức của ô báo cáo.

Không có quyền xem định nghĩa kỹ thuật thì yêu cầu người phụ trách cung cấp danh sách phụ thuộc hoặc xác nhận có kiểm soát. Giữ nút “chưa quan sát được”, tránh điền bảng nền theo trí nhớ hay xin quyền production chỉ để sơ đồ trông đầy đủ.

### 3.2. Hai sổ bằng chứng: đối tượng và quan hệ

Một danh sách node chỉ nói “có những gì”; một danh sách edge mới giải thích “nó biến đổi ra sao”. Với mỗi node, tối thiểu lưu:

| Trường hồ sơ node | Nội dung cần ghi |
|---|---|
| Định danh | Tên kỹ thuật đầy đủ, alias dùng trên sơ đồ và loại đối tượng |
| Nguồn ngữ cảnh | Hệ, client nếu áp dụng, edition/release; ngày kiểm tra |
| Phân loại | VDM.viewType, modeling pattern, capability thực tế hoặc chưa biết |
| Hợp đồng sử dụng | Release/status/lifecycle và phạm vi cách dùng đang đề nghị |
| Grain | Một dòng là dòng hạch toán, dòng Billing, thực thể master hay tổ hợp chiều |
| Khóa | Các thành phần giữ duy nhất và nơi mất khóa nếu tổng hợp |
| Ngữ nghĩa | Trường ngày, số tiền, currency role, đơn vị, quy tắc dấu |
| Điều kiện | Tham số, filter tĩnh, filter do consumer, trạng thái và ledger |
| Quyền | Danh tính/đường chạy kiểm tra, phạm vi được duyệt |
| Bằng chứng | Tài liệu/version, ảnh metadata hoặc xác nhận người phụ trách |

Với mỗi edge, ghi nguồn → đích, loại quan hệ, điều kiện ghép/lọc/nhóm/tính toán và kết quả kiểm thử trước–sau. Không chép một cardinality khai báo thành “đã chứng minh duy nhất”; vẫn cần mẫu dữ liệu ở ngữ cảnh dùng.

### 3.3. Phân biệt các loại đường nối

- **Đọc nguồn trực tiếp:** đối tượng đích lấy dữ liệu từ nguồn này trong định nghĩa đã kiểm tra.
- **Association:** cung cấp quan hệ có thể được tiêu thụ; không tự kết luận mọi truy vấn đều lấy tất cả trường của nhánh đó.
- **Tra text/value help:** giải thích cách tìm nhãn hoặc giá trị chọn, không đương nhiên là fact được cộng.
- **Tổng hợp/công thức:** thay đổi grain hoặc measure; phải ghi chiều bị bỏ và điều kiện tính.
- **Tiêu thụ từ ứng dụng:** app/query áp tham số, filter, presentation hoặc điều hướng; không nhất thiết xuất hiện trọn vẹn trong graph SQL của một view.

Dùng nét và chú giải khác nhau nếu cần. Một sơ đồ chỉ có mũi tên “liên quan” không đủ để phát hiện nhân tiền hoặc mất dòng.

## 4. Đọc bản đồ theo hai chiều và kiểm từng ranh giới

```mermaid
flowchart TD
    A["Câu hỏi và đường tiêu thụ cần bàn giao"] --> B["Định danh consumer và hệ nguồn đúng phiên bản"]
    B --> C["Consumption hoặc điểm truy cập thực tế"]
    C --> D["Composite và các phép biến đổi"]
    D --> E["Basic và khóa nghiệp vụ"]
    E --> F["Nguồn nền quan sát được hoặc xác nhận còn thiếu"]
    D -.-> G["Dimension và text theo ngữ cảnh"]
    E --> H["Mẫu chứng từ và tập khóa chuẩn"]
    G --> I["Kiểm duy nhất và phạm vi ghép"]
    H --> J["Đối chiếu dòng, dấu, tiền tệ, công ty"]
    I --> J
    J --> K["Kiểm kết quả và quyền qua đúng consumer"]
    K --> L["Hồ sơ chọn điểm tiêu thụ và các giới hạn"]
```

**Đọc ngược từ ô số:** consumer nào, measure nào, filter nào; lớp nào đã nhóm hay chuẩn hóa dấu; dòng nào thực sự góp vào giá trị. Đây là cách tìm nghĩa của kết quả.

**Đọc xuôi từ chứng từ:** chứng từ có nằm trong kỳ và trạng thái hợp lệ; khóa được giữ đến đâu; association có làm một dòng thành nhiều dòng; query có biến raw signed amount thành chỉ tiêu kinh doanh. Đây là cách kiểm tính đầy đủ và truy vết.

| Ranh giới | Phép kiểm tối thiểu | Sai lầm cần tránh |
|---|---|---|
| Nguồn → basic | Trường ngày/số tiền/khóa có đúng đối tượng; mẫu dòng nguồn truy được | So một bảng tổng với một tập dòng khác nghĩa |
| Basic → composite | Filter làm mất những khóa nào; join làm tăng số đối tác nào | Kết luận chỉ từ số tổng sau join |
| Composite → query | Grouping, đổi dấu, unit, formula và biến đầu vào | Đòi số dòng query bằng số dòng fact |
| Query → app | Selection hữu hiệu, display factor, thời điểm và scope người dùng | Lấy query của admin làm bằng chứng người thường |
| Điểm chọn → kho ngoài | Capability và phương thức kết nối cụ thể đã xác minh | Suy delta hoặc extraction từ lớp VDM |

Khi một query nhóm theo công ty, hai dòng kết quả có thể là đúng dù nguồn có sáu dòng. Bản đồ phải giữ đường từ hai dòng tổng về sáu khóa góp vào chúng; không cố “sửa” query thành sáu dòng nếu đầu ra không yêu cầu.

## 5. Sản phẩm mẫu: đọc lớp của nguồn doanh thu đã ghi sổ

### 5.1. Ngữ cảnh và những gì chỉ là dữ liệu học tập

Nhóm phân tích chọn nguồn FI đã ghi sổ của hệ giả định TEST-FI, client 100, ledger 0L, Posting Date từ 01/11 đến 30/11/2026. Bản dữ liệu R1 được khóa làm mẫu tại cutoff 03/12/2026 08:00, múi giờ Việt Nam. Currency role là tiền tệ công ty VND; bảng dùng triệu VND. Doanh thu kinh doanh dương bằng số đối của signed amount của nhóm tài khoản REV.

Các mã `N01`–`N05` dưới đây là **nhãn hồ sơ học tập, không phải tên CDS do SAP cung cấp**. Bài không tuyên bố tenant nào có đúng stack đó. Khi làm thật, phải thay bằng tên kỹ thuật và metadata quan sát được; một kết quả tính đúng của bài tập không phải bằng chứng app hoặc CDS cụ thể đã chạy.

### 5.2. Bộ dòng và kỳ vọng độc lập

Nguồn mẫu có sáu dòng REV và sáu dòng AR đối ứng cùng độ lớn, trái dấu. Các dòng AR giúp chứng từ cân bằng nhưng không được cộng vào measure doanh thu.

| Khóa rút gọn | Công ty | Nghiệp vụ | Signed REV | Doanh thu = −REV | Profit center |
|---|---|---|---:|---:|---|
| A100/2 | A | Hóa đơn ban đầu | −100 | +100 | PC10 |
| A101/2 | A | Đảo hóa đơn A100 | +100 | −100 | PC10 |
| A102/2 | A | Ghi thay thế | −90 | +90 | PC10 |
| A103/2 | A | Credit memo | +10 | −10 | PC10 |
| B200/2 | B | Hóa đơn | −70 | +70 | PC20 |
| B201/2 | B | Hóa đơn, chưa gán PC | −50 | +50 | Chưa gán |
| **Tổng** | **A+B** | **6 khóa REV** | **−200** | **200** | |

Khóa đầy đủ trong hồ sơ gồm hệ nguồn, client, ledger, company code, năm tài chính, số chứng từ và dòng hạch toán theo hợp đồng của nguồn mẫu. Nhãn A100 chỉ viết ngắn trong bảng; không được dùng nó làm khóa tích hợp thật.

```text
A: signed = -100 + 100 - 90 + 10 = -80; doanh thu = 80
B: signed = -70 - 50 = -120; doanh thu = 120
Toàn phạm vi: signed = -200; doanh thu = 200
Cả REV và AR: 12 dòng, signed tổng = 0
```

Tổng 0 của toàn nhật ký không mâu thuẫn với doanh thu 200: đó là hai tập tài khoản và hai số đo khác nhau. Nếu chỉ nhìn tên “Journal Entry” ở hai tầng, người phân tích dễ nhầm ranh giới này.

### 5.3. Bản đồ lớp đã hoàn thiện cho tình huống

| Node | Vai trò trong mẫu | Grain và đầu vào | Biến đổi quan trọng | Kết quả kiểm soát |
|---|---|---|---|---|
| N00 | Nguồn đã ghi sổ, ngoài lớp VDM | 12 dòng FI gồm REV/AR | Không coi toàn bộ signed sum là revenue | 12 khóa, signed tổng bằng 0 |
| N01 | Basic interface | Dòng hạch toán; đọc nguồn mẫu | Giữ khóa/ngày/currency, đặt tên nghiệp vụ | 12 khóa; tập REV có 6 khóa và signed −200 |
| N02 | Composite, provider phân tích trong mẫu | Dòng REV hợp lệ | Lọc REV, ledger 0L và kỳ; làm giàu PC không nhân dòng | 6 khóa, A −80/B −120/tổng −200 |
| N03 | Consumption query cho báo cáo | Công ty × currency trong selection | Nhóm, chuyển dấu thành revenue | A 80/B 120; tổng 200 |
| N04 | App tiêu thụ N03 | Cùng selection, theo danh tính | Hiển thị triệu VND; điều hướng nếu được phép | 80/120/200 phù hợp quyền |
| N05 | Master/text phục vụ N02 | Khóa PC và ngôn ngữ/hiệu lực theo mẫu | Cung cấp nhãn, không cung cấp tiền | Không đổi 6 khóa và signed −200 |

“Composite” và “provider phân tích” được ghi riêng, không có nghĩa mọi composite đều là provider. Trong hồ sơ thật phải có bằng chứng riêng cho từng phân loại.

| Edge | Nội dung đã chốt trong mẫu | Bằng chứng cần có khi triển khai thật |
|---|---|---|
| N00 → N01 | Mapping khóa và amount không đảo dấu | Định nghĩa/mapping đã kiểm; mẫu dòng trước–sau |
| N01 → N02 | Chỉ REV đã posted, cùng ledger và kỳ | Predicate hoặc xác nhận; danh sách dòng bị loại |
| N02 ↔ N05 | Một nhãn VI đúng phạm vi tại mốc hiệu lực; chưa gán vẫn giữ | Khóa/điều kiện ghép; số đối tác 0/1/n; ca thiếu PC |
| N02 → N03 | Nhóm theo company/currency; revenue = −signed REV | Measure/aggregation, selection và subtotal độc lập |
| N03 → N04 | Không đổi nghĩa; hệ số triệu ghi rõ | Lượt chạy với tham số/người dùng; ảnh hoặc file được phép |

Hồ sơ này đủ để thấy “mất ở đâu, nhân ở đâu, đổi dấu ở đâu”. Một sơ đồ N00 → N01 → N02 → N03 không kèm bảng sẽ bỏ sót ba điểm này.

### 5.4. Ba quyết định thiết kế và lý do

1. **Giữ định danh dòng tới ranh giới tổng hợp.** Khi N03 chỉ còn công ty × currency, vẫn phải truy ngược được về tập sáu khóa qua đường được hỗ trợ. Nhờ vậy có thể phát hiện thiếu cặp A100/A101 dù số ròng không đổi.
2. **Phân biệt số nguồn và chỉ tiêu hiển thị.** N02 có signed −200 và N03 có doanh thu 200 là cùng dữ kiện qua một phép đổi dấu có chủ ý. Không “sửa dấu” thêm lần nữa trong story. Không tự áp công thức của mẫu cho mọi tài khoản hoặc mọi API.
3. **Không để nhãn làm mất fact.** B201 chưa gán PC vẫn góp 50 vào doanh thu B. Đưa nó vào nhóm “chưa gán” và theo dõi chất lượng, thay vì inner join để xóa dòng cho bảng đẹp. Chỉ loại nếu hợp đồng chỉ tiêu thực sự yêu cầu và tác động được phê duyệt.

### 5.5. Những ngoại lệ làm lộ bản đồ sai

| Ca kiểm độc lập | Hiện tượng | Kết luận và cách xử lý |
|---|---|---|
| Bảng nhãn có VI/EN; phép ghép bỏ ngôn ngữ và làm mọi REV nhân hai | 12 dòng REV, signed −400, query 400 | Sai edge làm giàu; không đổi hệ số hiển thị để che |
| Loại cả A100/A101 vì nghĩ chứng từ đảo phải xóa | Còn 4 khóa, doanh thu vẫn 200 | Không đạt hợp đồng giữ dòng đã posted; tổng khớp chưa đủ |
| Inner join PC làm mất B201 | 5 khóa, A 80/B 70/tổng 150 | Thiếu 50 của B; giữ fact và nhóm chưa gán |
| Chuyển mọi fact sang công ty A bằng mapping sai | Tổng 200, A 200/B 0 | Sai phân bổ; chặn bằng subtotal và khóa nguồn |
| Credit memo A có tác động kinh doanh −5, posting 30/11 nhưng đến sau cutoff R1 | R2 có 7 khóa REV, A 75/B 120/tổng 195 | Lập bản R2, giải thích khóa mới và không ghi đè R1 |
| U-0 không có quyền với tập dữ liệu | Không thấy detail hoặc aggregate được bảo vệ | Không kết luận nguồn có doanh thu bằng 0 |

Các ca trên là các biến đổi **độc lập** của baseline, không cộng tác động với nhau. Ví dụ 400 và 150 không phải hai bước liên tiếp của cùng một lần chạy.

### 5.6. Ma trận nghiệm thu theo người dùng

| Người dùng mẫu | Phạm vi được duyệt | Query R1 kỳ vọng | Dòng REV khi được cấp drill | Không được tiết lộ |
|---|---|---|---|---|
| U-A | Chỉ A | 80 | A100/A101/A102/A103 | B 120 và tổng 200 nếu chưa được cấp |
| U-B | Chỉ B | 120 | B200/B201 | A 80 |
| U-AB | A+B | A 80/B 120/tổng 200 | Đủ 6 khóa | Dữ liệu ngoài kỳ/ledger/nguồn |
| U-0 | Không có scope | Không có thông tin của tập bảo vệ | Không có | 80/120/200 hoặc đường tải thay thế |

Quyền xem query không tự cho quyền đọc bảng, view phía dưới hoặc ứng dụng chứng từ. Bản đồ cần đánh dấu đường nào đã kiểm và danh tính nào đã dùng; preview của developer không thay phép thử consumer U-A.

## 6. Từ bản đồ lớp tới quyết định chọn điểm sử dụng

Sau khi hiểu stack, nhóm có thể cần hai đầu ra khác nhau: báo cáo phân tích nhúng và nguồn đưa sang Datasphere/BW. Hai đầu ra không nhất thiết dùng cùng điểm truy cập.

Đối với báo cáo, tìm đối tượng hỗ trợ đường tiêu thụ phân tích phù hợp, giữ công thức và tham số đã thống nhất. Đối với trích xuất, cần kiểm khả năng extraction, loại tải và kết nối được hỗ trợ riêng. Tài liệu Data Integration của Public Edition phân biệt full/delta và bằng chứng extraction-enabled; không suy từ lớp hoặc `C1` rằng mọi view đều có delta.

| Quyết định trong hồ sơ mẫu | Được chốt đến đâu? | Không được tuyên bố |
|---|---|---|
| Dùng đường N03 → N04 để học đối chiếu | Nêu rõ selection, grain và expected | N03 là một SAP query có thật |
| Chọn điểm trích xuất | Chưa chốt; cần tên kỹ thuật, capability, loại tải và connector | Lấy N01 vì “gần bảng nên nhanh nhất” |
| Tái sử dụng interface view | Chỉ sau khi kiểm release contract cho scenario | Cứ có tiền tố I_ là ổn định với mọi cách dùng |
| Mở rộng bằng custom view | Cần đối tượng được release cho cơ chế tương ứng | Dùng private view vì preview chạy được |
| Dùng nguồn sau upgrade | Đối chiếu lifecycle/successor và chạy ca hồi quy | Tên không đổi thì ngữ nghĩa/quyền không đổi |

SAP có các stability contract C0, C1, C2 cho những tình huống khác nhau. Việc tài liệu có nhắc C1 không thay bước xem đúng hợp đồng của đối tượng và cách dùng đang đề nghị. Không suy “C1 là bất kỳ API từ xa” hoặc “mọi API từ xa đều là nguồn extraction của kết nối này”.

## 7. Mẫu hồ sơ bàn giao và cách giữ các khoảng chưa biết

Mẫu dưới đây là hồ sơ phân tích, không phải cấu hình thực thi SAP và không chứa tên view thực. Nó tách quyết định đã có dữ kiện học tập khỏi điều kiện triển khai chưa được kiểm.

```yaml
map_id: VDM-REV-R1
source_context:
  system: TEST-FI
  client: "100"
  edition_release: "phai thay bang kiem ke he thong thuc"
  sample_cutoff: "2026-12-03T08:00:00+07:00"
business_contract:
  metric: "Doanh thu thuan FI da ghi so"
  date_role: PostingDate
  period: "2026-11"
  ledger: "0L"
  currency_role: CompanyCodeCurrency
  currency: VND
  presentation_unit: million
  formula_in_sample: "revenue = -signed_amount for REV lines"
lineage:
  - from: N01
    to: N02
    operation: "filter posted REV, ledger and posting period"
    grain_after: journal_entry_item
    expected_keys: 6
  - from: N02
    to: N03
    operation: "group company and currency, reverse sign once"
    grain_after: company_currency
    expected_business_amount: {A: 80, B: 120, TOTAL: 200}
open_conditions:
  - "Actual technical CDS names and effective annotations"
  - "Release contract and lifecycle for intended reuse"
  - "Extraction capability, load type and connection if requested"
  - "Authorized run evidence for each consumer identity"
publication_decision: "Hoc tap: expected da tinh; tenant: chua nghiem thu"
```

Khi nhận bằng chứng mới, cập nhật dòng tương ứng kèm ngày, người xác nhận và phạm vi áp dụng. Không xóa cột “chưa biết” bằng câu “theo chuẩn SAP”. Nếu một node là private/restricted reuse hoặc không có release phù hợp, bản đồ vẫn có thể mô tả nó như phụ thuộc nguồn; điều đó không cho phép chọn nó làm hợp đồng tích hợp mới.

## 8. Lỗi thường gặp và cách sửa

| Lỗi/cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dựa I_/C_ để kết luận tất cả lớp và capability | Chọn sai loại/đường dùng dù sơ đồ có vẻ chuẩn | Lưu annotation, mục đích và release riêng; tên chỉ hướng dẫn tìm kiếm |
| Coi CDS là bảng dữ liệu sao chép sẵn | Hứa giữ lịch sử hoặc cutoff mà không có cơ chế | Ghi điều kiện nguồn/thời điểm; thiết kế lưu bản đối chiếu riêng nếu cần |
| Vẽ association như mọi fact đã join vật lý | Hiểu sai tác động trường được chọn và grain | Phân loại edge, kiểm dữ liệu theo đúng selection/consumer |
| Bỏ khóa ngay từ basic | Không phát hiện mất cặp đảo net-zero | Giữ key lineage và so tập khóa trước điểm tổng hợp |
| Đồng nhất cube/query/extraction | Hứa trích xuất hoặc delta từ đối tượng chưa phù hợp | Kiểm modeling pattern, capability, release và connector riêng |
| So signed −200 với revenue 200 rồi báo sai | Đảo dấu thêm lần nữa, làm méo chỉ tiêu | Ghi phép biến đổi một lần và trace từng dòng |
| Loại master thiếu hoặc nhân text mà không kiểm | Case 150 hoặc 400 thay 200 | Kiểm số đối tác, ngôn ngữ, hiệu lực và giữ fact theo hợp đồng |
| Dùng kết quả admin xác nhận quyền mọi người | Rò aggregate hoặc có đường drill vượt scope | Chạy U-A/U-B/U-AB/U-0 qua đường tiêu thụ thật |
| Gán bảng nền theo trí nhớ rồi gọi “đã xác minh” | Hồ sơ không phản ánh release/khác biệt hệ | Đánh dấu chưa quan sát, xin xác nhận kỹ thuật đúng phạm vi |
| Chọn tầng thấp nhất vì “nhanh hơn” | Tự tái hiện sai logic và phụ thuộc không ổn định | Chọn theo hợp đồng/cách dùng, đo tải đại diện riêng |

## 9. Bài thực hành

### Bài 1. Phân loại không dựa vào tên

Hồ sơ giả định có ba đối tượng:

- V1 bắt đầu bằng I_, `viewType=COMPOSITE`, modeling pattern là cube, capability là provider cho analytical query.
- V2 bắt đầu bằng C_, `viewType=CONSUMPTION`, capability là analytical query.
- V3 bắt đầu bằng I_, `viewType=BASIC`, chưa có bằng chứng release/extraction.

Không có kết nối ngoài nào được cấu hình. Lập bảng ba dòng gồm lớp đã biết, cách dùng có bằng chứng, điều chưa biết và kết luận có được hứa trích xuất delta hay không. Không thêm tên kỹ thuật hoặc annotation ngoài dữ kiện.

### Bài 2. Đọc sự thay đổi grain và dấu

Mẫu độc lập này chỉ có các dòng đã posted của cùng ledger, kỳ và currency VND; đơn vị triệu VND. Tập N01 gồm 10 dòng FI, signed tổng bằng 0. Có 5 dòng REV: A −80, A +20, B −50, B −30, B +10; các dòng AR đối ứng cân bằng. N02 lọc REV và không thêm/bớt dòng; N03 nhóm công ty/currency rồi lấy đối số signed REV.

Lập bảng kiểm soát N01, N02, N03: số dòng, nghĩa số tiền, A/B/tổng khi phù hợp. Giải thích vì sao không thể đối chiếu mọi tầng bằng cùng “row count và sum amount”.

### Bài 3. Tổng đúng nhưng sơ đồ chưa chứng minh đủ

Baseline độc lập gồm các dòng đã posted cùng kỳ/ledger/currency VND, đơn vị triệu VND. Các dòng REV là A −100, A +100, A −90 và B −60: 4 khóa, signed −150. Target sau làm giàu chỉ còn A −90 và B −60, signed −150. Cả hai đều hiển thị revenue 150. Target dùng text tiếng VI nhưng không lưu khóa nguồn của hai dòng đã mất.

Nêu quyết định nghiệm thu, tập bằng chứng cần lấy lại, edge nghi ngờ và ca hồi quy phù hợp. Không kết luận nguyên nhân chỉ từ ảnh tổng 150; phân biệt điều đã chứng minh với giả thuyết.

### Bài 4. Chọn điểm báo cáo và điểm đưa sang kho

Nhóm muốn dùng Q cho báo cáo và đưa dữ liệu sang Datasphere. Bằng chứng giả định:

- Q là consumption query hỗ trợ đường phân tích đã chọn.
- I là composite interface được release cho cách tái sử dụng nội bộ đang xét.
- E có extraction-enabled và full-load được xác nhận theo hệ nguồn.
- Chưa có bằng chứng delta, connector hoặc quyền service account.
- U-A chỉ được A và expected là 80; admin thấy 200.

Viết biên bản quyết định có bốn mục: phần nào được chốt, phần nào có điều kiện, ít nhất bốn bằng chứng cần bổ sung và hai ca thử quyền/kết quả. Không đề nghị dùng admin hoặc truy cập trực tiếp bảng để bỏ qua blocker.

## 10. Câu hỏi tự kiểm tra

1. Vì sao một view có tiền tố I_ chưa đủ để xác định basic hay composite?
2. Modeling pattern và supported capabilities khác nhau thế nào trong hồ sơ lựa chọn nguồn?
3. Bản đồ SQL dependency có tự chứng minh quyền và selection cuối của app không? Vì sao?
4. Tại sao query có 2 dòng mà provider có 6 dòng có thể đúng, còn mất cặp đảo net-zero lại có thể sai?
5. Một view là C1-released có đủ để hứa delta sang mọi kết nối không? Cần bổ sung gì?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bốn bài thực hành</summary>

**Bài 1.** Bảng tối thiểu:

| Đối tượng | Lớp/ý định đã biết | Cách dùng có bằng chứng trong đề | Chưa biết | Hứa delta? |
|---|---|---|---|---|
| V1 | Composite; cube | Provider cho query trong phạm vi mô tả | Release, đường tiêu thụ, extraction và loại tải | Không |
| V2 | Consumption | Analytical query | Quyền, cấu hình app, release; extraction nếu định dùng khác | Không |
| V3 | Basic | Chưa đủ hồ sơ để chọn cách dùng mới | Release, capability, extraction, connector và delta | Không |

Không đổi V1 thành basic chỉ vì I_. Cột provider của V1 không biến nó thành query, và query của V2 không biến nó thành extractor.

**Bài 2.** Kết quả:

| Tầng | Số dòng | Số tiền/đối tượng so sánh đúng |
|---|---:|---|
| N01 | 10 | Toàn FI signed 0; riêng 5 dòng REV cần giữ để trace |
| N02 | 5 | A −60, B −70, signed toàn phạm vi −130 |
| N03 | 2 tổ hợp company/currency | Revenue A 60, B 70, tổng 130 |

N01 → N02 lọc nhóm tài khoản; N02 → N03 đổi grain và dấu. Đòi cả 10 dòng ở N03 hoặc so 0 với 130 mà bỏ nghĩa là sai cách đối chiếu. Cần so tập REV trước group, có mapping từ hai dòng tổng về năm khóa.

**Bài 3.** Chưa nghiệm thu theo hợp đồng giữ đủ dòng posted: thiếu hai khóa A −100/A +100 dù tổng signed và revenue bằng nhau. Điều đã chứng minh là thiếu hai khóa net-zero, chưa chứng minh do join text. Lấy tập khóa trước/sau edge, predicate/trạng thái, số đối tác và log lần chạy; kiểm xem bị filter, anti-join, khử trùng hay lấy sai phiên bản. Ca hồi quy phải giữ nguyên bốn khóa, signed −150, A 90/B 60, đúng ngôn ngữ/hiệu lực. Nếu consumer đã group, cung cấp bằng chứng provider hợp lệ thay vì đòi query hiện bốn dòng.

**Bài 4.** Biên bản phù hợp có trạng thái **chấp nhận ứng viên, chưa nghiệm thu triển khai**:

| Mục | Quyết định, điều kiện hoặc bằng chứng | Người xác nhận theo vai trò |
|---|---|---|
| Phần báo cáo | Q phù hợp đường phân tích theo đề; chỉ nghiệm thu sau đối chiếu/người dùng/tham số/cutoff | Chủ chỉ tiêu và người phụ trách báo cáo |
| Phần đưa sang kho | E là ứng viên full-load; chưa chốt connector, quyền hay delta | Chủ nguồn và người phụ trách tích hợp |
| Không suy ra | I được release không đủ suy extraction; admin 200 không chứng minh quyền U-A | Người duyệt kiến trúc và phân quyền |
| Bằng chứng 1 | Metadata, release và capability của Q/I/E ở đúng hệ, edition/release | Chủ nguồn/CDS |
| Bằng chứng 2 | Connector, phương thức truy cập và full-load được hỗ trợ cho đúng cặp nguồn–đích | Người phụ trách tích hợp |
| Bằng chứng 3 | Phạm vi service account và U-A đã được duyệt; tách quyền consumer với quyền nguồn | Người phụ trách phân quyền |
| Bằng chứng 4 | Mapping khóa/grain, công thức, currency, tập chứng từ và cutoff của bản đối chiếu | Chủ chỉ tiêu cùng QA dữ liệu |
| Bằng chứng 5 | Log tải, log nhận lại và bảng kiểm soát số dòng/khóa/subtotal | Người vận hành và QA dữ liệu |

Hai ca nghiệm thu tối thiểu phải ghi được đầu vào và điều kiện đạt:

| Ca | Đầu vào và thao tác | Kết quả kỳ vọng và bằng chứng |
|---|---|---|
| Q-U-A | U-A chạy Q với cùng selection của mẫu, chỉ scope A | Revenue 80; tập đóng góp hợp lệ của A khi được cấp drill. Không lộ B 120 hoặc tổng 200 qua đầu ra ngoài quyền. Lưu run identity, bộ lọc hữu hiệu, đối chiếu và ca thử truy cập B bị chặn |
| E-FULL | Service account chỉ đọc scope đã duyệt; tải toàn bộ phạm vi đó, rồi nhận lại nguyên bản theo quy trình đích | So đúng tập khóa/số tiền với nguồn ở cùng cutoff; nhận lại không tăng fact hiện hành. Nếu scope là A+B thì expected A 80/B 120/tổng 200; nếu chỉ A thì expected 80, không tự mở scope để đạt 200. Lưu log và bảng kiểm soát trước/sau; không gọi ca này là delta |

Không có bằng chứng connector hoặc quyền dịch vụ thì ca E-FULL ở trạng thái **chưa chạy**, không ghi PASS. Các vai trò trên là người cần xác nhận, không phải tên người đã thực sự duyệt; không thay “chưa biết” bằng “chắc SAP hỗ trợ”.

</details>

<details>
<summary>Đối chiếu năm câu hỏi tự kiểm tra</summary>

1. `I_` dùng cho cả basic và composite interface. Cần xem metadata `VDM.viewType` và định nghĩa thực tế; tiền tố chỉ gợi ý.
2. Modeling pattern ghi ý định chính; capability mô tả những cách tiêu thụ phù hợp. Đây là hai cột, không thay release hoặc kiểm thử.
3. Không. Dependency Analyzer mô tả phụ thuộc SQL; app còn selection, tham số, ngữ cảnh/quyền và presentation của đường chạy. Phải có bằng chứng consumer.
4. Nhóm theo hai công ty làm sáu dòng thành hai có thể đúng grain mới nếu amount và key lineage bảo toàn. Mất cặp đảo trước group làm thiếu posted facts; net-zero chỉ che thiếu.
5. Không. Cần extraction-enabled và loại tải, đúng edition/release, connector/hạn chế, cấu hình, quyền và kiểm chứng tải. Full-load không là bằng chứng delta.

</details>

## 12. Checklist nghiệm thu bản đồ lớp

- [ ] Có một câu hỏi nghiệp vụ, nguồn và đường tiêu thụ rõ ràng.
- [ ] Ghi hệ, client nếu áp dụng, edition/release và thời điểm lấy bằng chứng.
- [ ] Tên kỹ thuật được xác minh; alias học tập không bị dùng như tên CDS thật.
- [ ] Tách lớp VDM, modeling pattern, capability và release/status trong hồ sơ.
- [ ] Mỗi node nêu grain, khóa, trường ngày, currency role, đơn vị và quy tắc dấu.
- [ ] Mỗi edge có loại quan hệ và điều kiện lọc/ghép/group/tính đã xác minh hoặc đánh dấu chưa biết.
- [ ] Kiểm tập khóa và số dòng trước tổng hợp, gồm cặp đảo có tổng ròng bằng 0.
- [ ] Đối chiếu số nguồn và chỉ tiêu qua từng phép đổi dấu/đơn vị, không ép tổng khớp.
- [ ] Có subtotal theo công ty/currency, không chỉ duyệt grand total.
- [ ] Thử master thiếu/text nhiều ngôn ngữ hoặc hiệu lực chồng khi phù hợp.
- [ ] Thử quyền qua đúng consumer, phân biệt không có quyền với giá trị 0.
- [ ] Điểm tái sử dụng/trích xuất được kiểm riêng; không hứa delta theo tiền tố/tầng.

## 13. Ghi nhớ

Bản đồ lớp tốt không cần vẽ toàn bộ hệ SAP. Nó cần đủ để người khác trả lời: đối tượng nào cung cấp gì, một dòng nghĩa là gì, số bị đổi ở đâu, quyền nào áp dụng và điểm dùng mới có đủ bằng chứng chưa. Dừng tại một nhánh chưa xác minh là trung thực hơn vẽ một đường hợp lý nhưng không tồn tại trong nguồn.

## Tài liệu tham khảo

Các nguồn sau là tài liệu chính thức đã dùng để xác minh khái niệm và công cụ. Chọn lại đúng edition/release của hệ khi áp dụng; các ca số liệu, alias và hồ sơ trong bài là dữ liệu học tập tự xây, không phải kết quả đã chạy trên SAP.

1. [SAP — VDM Layers and View Types](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/0a875bc7a005465aad92c08becc11776.html): tra basic/composite/consumption, mục đích và giới hạn tái sử dụng của các nhóm view; đối chiếu bản tài liệu với edition/release thực tế.
2. [SAP — Naming Conventions in the Virtual Data Model](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/8a8cee943ef944fe8936f4cc60ba9bc1.html): tra tiền tố/hậu tố; dùng tên để định hướng, không thay metadata.
3. [SAP — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/6a6ff32b25dd473080e6aeddbefecfca.html): phân biệt supported capabilities và modeling pattern, các giá trị cho query/provider/modeling/extraction.
4. [SAP — Stability Contracts for CDS Views](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/2e4edbede2f94fb7b7f6eac856c02b19.html): tra C0/C1/C2, tính ổn định và ngữ cảnh sử dụng.
5. [SAP S/4HANA Cloud Public Edition — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): khám phá view/annotation/capability và danh sách extraction-enabled theo quyền/tính năng được hỗ trợ.
6. [SAP ADT — ABAP CDS Troubleshooting](https://help.sap.com/docs/abap-cloud/abap-development-tools-user-guide/abap-cds-troubleshooting): phân biệt Active Annotations, Annotation Propagation và Dependency Analyzer; chỉ dùng khi môi trường và quyền phù hợp.
7. [SAP S/4HANA Cloud Public Edition — Data Integration](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/c3a5da91691d4ebd89748d9f40af7a4c.html): kiểm bằng chứng extraction-enabled và full/delta của nguồn Public Edition, không suy mọi view hoặc connector đều hỗ trợ như nhau.
