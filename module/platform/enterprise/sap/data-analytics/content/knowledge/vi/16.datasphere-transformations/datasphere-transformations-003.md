# Kiểm tra loại join và quan hệ một-một, một-nhiều, nhiều-nhiều

> **Trọng tâm bài học:** Loại join quyết định dòng nào được giữ, predicate quyết định cặp nào được ghép, còn cardinality là cam kết về số đối tác chứ không phải lệnh khử trùng.
> **Nguyên tắc cốt lõi:** Chỉ chấp nhận phép ghép khi grain, khóa, multiplicity, đối tác và tiền theo từng currency đều đúng tại cùng phạm vi; tổng tiền khớp không bù được một quan hệ sai.

## Mục tiêu học tập

- Phân biệt join type, predicate và cardinality khai báo bằng tập dòng cụ thể.
- Dự đoán số cặp của quan hệ một-một, một-nhiều và nhiều-nhiều theo grain và hướng ghép.
- Kiểm chứng tính duy nhất, coverage và chính sách NULL ở cả hai phía, không suy từ một mẫu nhỏ.
- Tính lại số dòng, multiplicity từng khóa và tổng có dấu theo currency để phát hiện mất hoặc nhân chứng từ.
- Thiết kế phép kiểm cho bridge phân bổ, hiệu lực thời gian và vị trí filter mà không chữa lỗi bằng DISTINCT.
- Viết biên bản tách bảo toàn fact, chất lượng enrichment và phần SAP runtime chưa được kiểm.

Một view chạy được và có tổng tiền trông hợp lý chưa chứng minh phép ghép dữ liệu đúng. Join có thể loại một chứng từ chưa có dữ liệu chủ, nhân đôi một khoản tiền khi gặp hai bản ghi tham chiếu, hoặc gán sai công ty trong khi số dòng vẫn không đổi. Bài này đặt phép kiểm ở mức dòng chứng từ trước khi đi lên báo cáo tổng hợp.

Bài thuộc chương **Biến đổi Datasphere**, module **SAP_DATA_ANALYTICS**. Trong chuỗi xây dựng và kiểm chứng sản phẩm dữ liệu từ chứng từ SAP, mục tiêu ở đây là giải thích được mỗi dòng sau join đến từ đâu, tại sao nó có mặt và số tiền nào được phép cộng. Không suy rằng cardinality của một quan hệ nghiệp vụ đã được bảo đảm chỉ vì mô hình có nhãn một-một hay nhiều-một.

**Ranh giới thực hành:** Tất cả mã hệ thống, khách hàng, chứng từ, số tiền và ảnh dữ liệu dưới đây đều do bài học tạo ra. JavaScript chỉ mô phỏng trên mảng trong bộ nhớ; SQL là mẫu thiết kế chỉ đọc, không phải câu lệnh đã chạy trên SAP. Không kết nối tenant, không nhập dữ liệu thật, không import, deploy, bật chia sẻ hay thay đổi quyền. Kết quả mô phỏng không chứng nhận runtime SAP Datasphere.

## 1. Tách ba câu hỏi trước khi chọn cardinality

### 1.1 Join type chọn tập dòng, điều kiện join chọn cặp dòng

**Join type** trả lời phải giữ bên nào khi không tìm được đối tác. **Điều kiện join** trả lời cặp dòng cụ thể có được ghép hay không. Hai quyết định này không thay thế nhau.

Ví dụ, đổi Inner thành Left giúp giữ một dòng chứng từ chưa có khách hàng trong bảng tham chiếu. Nhưng nếu thiếu điều kiện công ty, Left vẫn có thể ghép chứng từ với khách hàng cùng mã ở hai công ty và nhân đôi số tiền. Ngược lại, điều kiện đầy đủ không làm Inner giữ lại dòng không có đối tác.

Trong graphical view, SAP Datasphere có các loại Cross, Inner, Left, Right và Full; phần Mappings xác định các cột ghép. Tài liệu cũng nêu mapping có thể được gợi ý theo tên cột, nên phải xem lại ý nghĩa thay vì chấp nhận tên giống nhau là đủ. Cardinality là thuộc tính riêng và có thể thấy trong SQL preview. [SAP: Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md).

| Loại | Dòng có đối tác | Dòng trái không có đối tác | Dòng phải không có đối tác | Câu hỏi thường dùng trong bài |
|---|---|---|---|---|
| Inner | Mỗi cặp thỏa điều kiện tạo một dòng | Không giữ | Không giữ | Những chứng từ nào ghép được? |
| Left | Mỗi cặp thỏa điều kiện tạo một dòng | Giữ một dòng, phần phải NULL | Không giữ | Có giữ đầy đủ chứng từ và đánh dấu thiếu tham chiếu không? |
| Right | Mỗi cặp thỏa điều kiện tạo một dòng | Không giữ | Giữ một dòng, phần trái NULL | Những tham chiếu nào không có chứng từ trong phạm vi? |
| Full | Mỗi cặp thỏa điều kiện tạo một dòng | Giữ | Giữ | Hai phía có phần không nối được nào? |
| Cross | Mọi cặp trái–phải, không dùng điều kiện ghép | Không có nhánh bù NULL | Không có nhánh bù NULL | Kiểm soát tích Descartes khi đó thật sự là yêu cầu |

Bảng nói về dòng vật lý theo ngữ nghĩa đa tập, chưa dùng DISTINCT. Với hai bên đều có nhiều dòng chung khóa, Inner không trả về “một dòng chung” mà trả về tất cả các cặp thỏa điều kiện. Left cũng không hứa một dòng đầu ra cho mỗi dòng trái: nó chỉ bảo đảm không bỏ dòng trái ở chính phép join đó.

### 1.2 Grain phải được viết thành một câu có thể kiểm

**Grain** là ý nghĩa của một dòng. Trong bài này:

- Fact: một dòng chứng từ theo đủ `system, client, ledger, company, fiscalYear, document, item`.
- Customer snapshot: một bản ghi khách hàng tại ảnh dữ liệu được chốt, theo `system, client, company, customer`.
- Bridge phân bổ ở phần sau: một quan hệ khách hàng–nhóm, không phải một bản ghi khách hàng duy nhất.

Một mã chứng từ có thể lặp ở công ty hoặc năm khác. Một mã khách hàng có thể xuất hiện ở nhiều công ty. Cột `rowId` chỉ là nhãn của fixture để trình bày bằng chứng, không phải khóa chứng từ SAP chuẩn. Không bỏ các trường khóa chỉ vì tám dòng ví dụ chưa đủ lớn để tạo mọi va chạm.

Trước khi xem count, hãy viết: “Sau phép ghép tham chiếu tùy chọn này, tôi vẫn cần đúng một dòng cho mỗi khóa dòng chứng từ và giữ nguyên số tiền có dấu, nguyên tệ.” Câu đó tạo ra các phép kiểm cụ thể: đủ khóa, không thêm khóa, mỗi khóa xuất hiện một lần, payload fact không đổi, thuộc tính tham chiếu đúng phạm vi.

### 1.3 Cardinality khai báo là một giả định cho mô hình, không phải lệnh khử trùng

Trong cách đọc **trái TO phải**, phần bên phải cho biết một dòng trái có thể khớp bao nhiêu dòng phải; phần bên trái nói chiều ngược lại. Do đó:

| Khai báo | Với mỗi dòng trái | Với mỗi dòng phải | Có được có dòng không khớp không? |
|---|---|---|---|
| ONE TO ONE | Tối đa một dòng phải | Tối đa một dòng trái | Có, ở cả hai phía |
| MANY TO ONE | Tối đa một dòng phải | Không giới hạn dòng trái | Có |
| ONE TO MANY | Không giới hạn dòng phải | Tối đa một dòng trái | Có |
| MANY TO MANY | Không giới hạn | Không giới hạn | Có |
| MANY TO EXACT ONE | Đúng một dòng phải | Không giới hạn dòng trái | Không được thiếu đối tác phía phải cho bất kỳ dòng trái thuộc phạm vi đã cam kết |

SAP HANA SQL phân biệt `ONE` là 0 hoặc 1, `EXACT ONE` là đúng 1; `MANY` không đặt giới hạn 0, 1 hay nhiều. Đây là thông tin có thể dùng cho tối ưu, vì vậy phải khớp dữ liệu và kết quả truy vấn. Không coi `MANY` là bắt buộc phải có ít nhất hai dòng. [SAP HANA Cloud: SELECT Statement, join cardinality](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html).

Nếu đổi nhãn MANY TO MANY thành MANY TO ONE, hệ thống không vì thế chọn hộ một bản tham chiếu đúng. Đó cũng không tương đương `GROUP BY`, `DISTINCT` hay quy tắc chọn phiên bản. Sai khai báo có thể làm phép tối ưu dựa vào một giả định không đúng. Tài liệu HANA có các tình huống giá trị measure thay đổi do join pruning với cardinality sai; không suy rằng mọi query sẽ luôn biểu hiện sai bằng cùng một kiểu nhân dòng. [SAP: Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/impact-of-incorrect-join-cardinality-settings).

### 1.4 Từ hợp đồng tới kết luận có giới hạn

Sơ đồ là trình tự kiểm chứng của bài, không phải luồng tự động của Datasphere. Nhánh tham chiếu thiếu vẫn có thể giữ fact bằng Left, nhưng cổng enrichment phải có kết luận riêng.

```mermaid
flowchart TD
    A["Chốt sản phẩm grain và ảnh dữ liệu"] --> B["Ghi đủ predicate loại join và vị trí filter"]
    B --> C["Đo khóa lỗi tính duy nhất và số match hai chiều"]
    C --> D{"Quan hệ đáp ứng hợp đồng?"}
    D -- Không --> H["Giữ ngoại lệ và xác minh domain hoặc phiên bản"]
    D -- Có --> E["Đối chiếu khai báo ONE MANY hoặc EXACT ONE"]
    H --> F["Thử thiết kế độc lập trên fixture đã nêu"]
    E --> F
    F --> G["So khóa cặp multiplicity và payload fact"]
    G --> I["So tổng riêng currency và tính cộng được"]
    I --> J{"Các cổng cho đúng sản phẩm đều đạt?"}
    J -- Chưa --> K["HOLD hoặc UNKNOWN và nêu bằng chứng cần bổ sung"]
    J -- Có --> L["PASS riêng phạm vi đã chứng minh"]
    K --> M["Lưu biên bản không gán kết quả cho SAP runtime"]
    L --> M
```

## 2. Hợp đồng và dữ liệu tổng hợp có thể đối chiếu từng dòng

### 2.1 Phạm vi kiểm chứng

Tên ca: `LAB_JOIN_C17`. Hai ảnh `F_C17` và `C_C17_RAW` được coi là đã chốt cùng một phạm vi học tập. Không có watermark hay khả năng snapshot thực của connector nào được ngầm giả định.

| Mục | Quy ước của fixture |
|---|---|
| Hệ thống / client / ledger / năm | `S4_LAB` / `100` / `0L` / `2026` |
| Công ty fact | VN10 và VN20, báo riêng khi cần |
| Khóa dòng fact | Bảy trường đã nêu ở mục 1.2; giữ chuỗi và số 0 đầu |
| Khóa tham chiếu dự kiến | system + client + company + customer, tại ảnh đã chốt |
| Predicate chuẩn | Bốn cặp cột bằng nhau; NULL không bằng NULL |
| Chỉ tiêu | Tổng signedMinor theo currency; không cộng VND với USD |
| Đơn vị | VND có 0 chữ số thập phân; USD có 2; `10000` USD minor units là 100,00 USD |
| Mục tiêu bảo toàn | Một dòng đầu ra trên mỗi khóa fact, không đổi payload fact |
| Tham chiếu thiếu | Giữ fact khi dùng Left, gắn cờ thiếu; chưa chứng nhận báo cáo theo nhóm khách hàng |
| Ràng buộc kết luận | Tách PASS bảo toàn fact của fixture khỏi HOLD chất lượng tham chiếu và runtime chưa kiểm |

Đơn vị trên là hợp đồng riêng của bài, không phải quy tắc chuyển đổi tiền tệ phổ quát cho mọi trường tiền SAP. Trước khi dùng một CDS hay bảng thật, phải xác nhận currency key, đơn vị, dấu và kiểu dữ liệu của chính trường nguồn đó.

### 2.2 Tám dòng chứng từ

Các trường `system=S4_LAB`, `client=100`, `ledger=0L`, `fiscalYear=2026` có ở mọi dòng, được lược khỏi bảng cho dễ đọc nhưng vẫn có trong oracle.

| Nhãn | company | document | item | customer | postingDate | currency | signedMinor |
|---|---|---|---|---|---|---|---:|
| F01 | VN10 | 000100 | 001 | C01 | 2026-12-05 | VND | 1000000 |
| F02 | VN10 | 000100 | 002 | C01 | 2026-12-20 | VND | 200000 |
| F03 | VN10 | 000200 | 001 | C02 | 2026-12-06 | VND | -100000 |
| F04 | VN10 | 000300 | 001 | C03 | 2026-12-07 | USD | 10000 |
| F05 | VN10 | 000400 | 001 | C04 | 2026-12-08 | USD | 0 |
| F06 | VN10 | 000500 | 001 | NULL | 2026-12-09 | VND | 300000 |
| F07 | VN10 | 000600 | 001 | C99 | 2026-12-10 | VND | 50000 |
| F08 | VN20 | 000700 | 001 | C01 | 2026-12-11 | VND | 400000 |

Kiểm tay trước khi đọc tiếp: VND là `1000000 + 200000 - 100000 + 300000 + 50000 + 400000 = 1850000`; USD là `10000 + 0 = 10000` minor units. Tám dòng có tám khóa fact. Dòng F05 bằng 0 vẫn là một sự kiện hợp lệ cần giữ; F03 âm vẫn tham gia kiểm dấu và tổng.

### 2.3 Bảy dòng tham chiếu thô

Các dòng tham chiếu đều có `system=S4_LAB`, `client=100`. `M07` cố ý có khóa customer NULL để thử chính sách chất lượng. Nó không phải khách hàng “mặc định” được phép ghép với mọi fact thiếu khách hàng.

| Nhãn | company | customer | region | Vai trò trong phép kiểm |
|---|---|---|---|---|
| M01 | VN10 | C01 | NORTH | Một bản ghi dùng bởi F01 và F02 |
| M02 | VN10 | C02 | SOUTH | Đối tác của F03 |
| M03 | VN10 | C03 | EXPORT | Đối tác của F04 |
| M04 | VN10 | C04 | DOMESTIC | Đối tác của F05 |
| M05 | VN20 | C01 | CENTRAL | Đối tác của F08; chứng minh phải có company trong predicate |
| M06 | VN10 | C77 | UNUSED | Khách hàng hợp lệ nhưng không có fact trong tám dòng |
| M07 | VN10 | NULL | INVALID_KEY | Dòng tham chiếu lỗi khóa, cần quarantine |

Ở bốn cột khóa đầy đủ, sáu bản ghi có khóa khác NULL là duy nhất. Điều đó không biến M07 thành hợp lệ; báo riêng `rightInvalidKeyRows=1`. Việc M06 không có fact trong kỳ không tự nó là lỗi, vì tập khách hàng có thể rộng hơn tập phát sinh chứng từ.

Từ trái sang phải, các cặp chuẩn là F01–M01, F02–M01, F03–M02, F04–M03, F05–M04, F08–M05. F06 và F07 không có đối tác; từ phải nhìn lại, M06 và M07 không có fact. Với predicate chuẩn, một dòng phải như M01 khớp hai dòng trái, còn mỗi dòng trái khớp tối đa một dòng phải: quan hệ quan sát được là nhiều-một, không phải một-một.

## 3. Dự đoán hình dạng kết quả rồi mới xem tổng

### 3.1 Đếm bằng số cặp, không đếm bằng số mã khác nhau

Gọi `m(f)` là số dòng phải khớp một dòng fact f theo đúng predicate, filter và ảnh dữ liệu đang kiểm. Khi chưa có filter sau join:

- Inner có số dòng bằng tổng `m(f)` của mọi fact.
- Left có số dòng bằng tổng `max(1, m(f))`.
- Full có số dòng bằng số dòng Inner cộng số dòng trái không khớp cộng số dòng phải không khớp.
- Right có số dòng bằng số dòng Inner cộng số dòng phải không khớp.
- Cross giữa L dòng và R dòng có L×R dòng.

Với equi-join, nếu một giá trị khóa so sánh được có `l(k)` dòng trái và `r(k)` dòng phải, riêng khóa đó đóng góp `l(k) × r(k)` cặp. Các khóa chứa NULL phải được xử lý theo predicate thật, không gộp thành một khóa NULL có thể ghép tùy tiện. Đây là lý do phân bố tần suất từng khóa hữu ích hơn một câu “mỗi bảng có bao nhiêu dòng”.

Ở baseline, vector m theo F01…F08 là `[1,1,1,1,1,0,0,1]`. Tổng cặp là 6; Left thêm hai dòng không khớp thành 8. Đếm khóa fact DISTINCT sau Left vẫn là 8, nhưng ở các ca lỗi phía dưới, DISTINCT khóa có thể vẫn là 8 dù số dòng đã tăng.

### 3.2 Bảng kết quả chuẩn trên tham chiếu RAW

| Ca độc lập | Dòng đầu ra | Khóa fact xuất hiện | Dòng bù chỉ có phía phải | Tổng fact VND | Tổng fact USD minor | Ý nghĩa |
|---|---:|---:|---:|---:|---:|---|
| Inner chuẩn | 6 | 6 | 0 | 1500000 | 10000 | Mất F06/F07 vì không có đối tác |
| Left chuẩn | 8 | 8 | 0 | 1850000 | 10000 | Giữ đủ fact, hai cờ thiếu tham chiếu |
| Right chuẩn | 8 | 6 | 2 | 1500000 | 10000 | Có thêm M06/M07 không có fact |
| Full chuẩn | 10 | 8 | 2 | 1850000 | 10000 | Thấy phần không nối được ở cả hai phía |
| Cross RAW | 56 | 8 | 0 | 12950000 | 70000 | Mỗi fact được ghép với cả 7 dòng phải |

Các tổng trong bảng chỉ cộng những dòng có phía fact và giữ currency của fact. Hai dòng chỉ có phía phải của Right/Full có fact amount NULL, không được diễn giải là chứng từ có giá trị 0. Nếu công cụ hiển thị NULL thành 0 cho thuận mắt, vẫn phải giữ cờ hiện diện fact để không làm sai mẫu số hay số chứng từ.

**Không đổi baseline giữa chừng:** Nếu quarantine M07 trước join, nguồn phải sạch còn 6 dòng. Left vẫn có 8 dòng như cũ; Full chỉ còn 9 dòng và Cross còn 48. Không dùng count Full=10 từ RAW để đối chiếu kết quả lấy từ nguồn đã lọc rồi gọi đó là một lỗi kỹ thuật.

### 3.3 Một-một, một-nhiều và nhiều-nhiều đều phụ thuộc cặp nguồn cụ thể

Dùng một danh sách khách hàng duy nhất làm trái và các dòng chứng từ làm phải thì quan hệ đang xét đảo thành một-nhiều. Đó không phải tính chất mới của mã khách hàng, chỉ là đổi grain và hướng join. Nếu thêm một bảng phân nhóm có hai dòng cho C01 vào trái hoặc phải của các dòng chứng từ C01, cả hai phía cùng có nhiều dòng chung khóa; phép join là nhiều-nhiều trên khóa đó.

Không kết luận mọi quan hệ của một bảng là nhiều-một chỉ vì bảng từng có một quan hệ như vậy. Fact với customer snapshot, fact với danh mục nhiều ngôn ngữ và fact với bảng phân bổ là ba cặp khác nhau, cần ba predicate và ba hợp đồng kết quả khác nhau.

Để kiểm một-một, phải đo hai chiều: không fact nào khớp trên một tham chiếu, đồng thời không tham chiếu nào khớp trên một fact. Baseline không đáp ứng chiều thứ hai vì M01 khớp F01/F02. Một mẫu chỉ lấy F01 sẽ không thấy vi phạm đó; mẫu nhỏ không chứng minh ràng buộc toàn bộ.

## 4. Các ca sai phải phát hiện được, kể cả khi tổng vẫn đẹp

### 4.1 Bỏ company: đúng kiểu dữ liệu nhưng sai miền định danh

Ca A độc lập chỉ bỏ `company` khỏi predicate, vẫn giữ system/client/customer. Ba fact mang C01 là F01, F02 và F08 đều khớp cả M01 lẫn M05. Left cho 11 dòng, tám khóa fact, thêm ba bản sao theo grain fact; VND lên 3450000, USD vẫn 10000. Có ba cặp ghép xuyên công ty.

Phần tăng VND là `1000000 + 200000 + 400000 = 1600000`. Không sửa bằng cách chọn đại M01 vì “VN10 là công ty chính”; F08 thật sự thuộc VN20. Cách sửa là phục hồi predicate đúng hợp đồng hoặc xin xác nhận nếu domain khóa nguồn không giống giả định, rồi đối chiếu lại từng cặp.

### 4.2 Khóa tham chiếu bị trùng: cardinality không dọn dữ liệu hộ

Ca B độc lập thêm M08 có cùng system/client/company/customer với M01, region `NORTH_COPY`. F01 và F02 mỗi dòng có hai đối tác. Left có 10 dòng, VND 3050000 và USD 10000; m lớn nhất là 2. Đổi nhãn cardinality thành MANY TO ONE không làm M08 biến mất về mặt nghiệp vụ.

Cần phân loại bản trùng trước: khác phiên bản hiệu lực, khác ngôn ngữ, khác loại vai trò, hay lỗi sao chép thật? Nếu đó là hai phiên bản có hiệu lực khác nhau thì predicate thiếu thời gian. Nếu cả hai cùng hiệu lực cho cùng grain thì giữ ngoại lệ để chủ dữ liệu giải quyết. `ROW_NUMBER` không có thứ tự nghiệp vụ được duyệt chỉ biến một lựa chọn ngẫu nhiên thành câu SQL trông có vẻ có quy tắc.

### 4.3 Ghép NULL với NULL: số dòng và tiền có thể không đổi mà thuộc tính sai

Ca C độc lập dùng quy tắc sai: thay customer NULL ở cả hai phía bằng cùng một sentinel rồi so bằng. F06 bắt đầu khớp M07. Left vẫn có 8 dòng và tổng vẫn 1850000 VND/10000 USD minor. Tuy nhiên, F06 đã được gán `INVALID_KEY` như thể có dữ liệu chủ hợp lệ; danh sách thiếu tham chiếu còn một dòng thay vì hai.

Do đó cần kiểm cặp mong đợi và chính sách NULL, không chỉ count và SUM. Trong oracle, phép so mô phỏng equi-join chỉ trả true nếu cả hai giá trị khác NULL và bằng nhau. Không dùng trực tiếp JavaScript `null === null`, vì hành vi đó không đại diện điều kiện bằng thông thường của SQL. Blank, chuỗi `"NULL"`, giá trị 0 và SQL NULL cũng không mặc nhiên là cùng một trường hợp.

Nếu nghiệp vụ thật cần “unknown member”, hãy thiết kế một thành viên chưa xác định có mã riêng, nguồn gốc và quy tắc gán được phê duyệt. Không dùng nó để che nguồn thiếu khóa, xóa số lượng ngoại lệ hoặc tuyên bố đã tìm thấy đối tác nguồn.

### 4.4 Lọc sau Left: mất khả năng giữ chứng từ

Giả sử yêu cầu là giữ mọi fact và chỉ lấy thuộc tính customer region NORTH khi có. Hai thiết kế khác nhau:

1. Lọc bảng phải còn NORTH trước join, sau đó Left với fact: vẫn có 8 dòng; chỉ F01/F02 nhận thuộc tính NORTH, sáu fact khác có phần phải NULL.
2. Left với toàn bộ tham chiếu rồi áp `WHERE region='NORTH'`: chỉ còn F01/F02, 2 dòng và VND 1200000.

Thiết kế thứ hai có thể đúng nếu sản phẩm thật sự chỉ muốn doanh thu NORTH đã được phân loại. Nó sai nếu dùng để chứng nhận đã bảo toàn đủ chứng từ. Nêu rõ filter ở đâu, áp vào cột bên nào và xử lý NULL thế nào trong tiêu chí nghiệm thu.

Đừng chỉ thêm `OR region IS NULL` mà chưa đọc lại yêu cầu: cách đó vẫn loại các fact có đối tác SOUTH/EXPORT/DOMESTIC/CENTRAL và có thể đưa cả ngoại lệ thiếu khách hàng vào một báo cáo vùng. Vị trí filter là một phần của hợp đồng dữ liệu, không phải mẹo chỉnh count.

### 4.5 Dòng 0, tổng ròng và DISTINCT không bảo vệ grain

Ca D độc lập bỏ F05 khỏi kết quả Left chuẩn. Tổng hai currency không đổi vì F05 có giá trị 0. Nhưng còn 7 khóa thay vì 8, nên ca bảo toàn fact phải FAIL. Kiểm hiện diện khóa bắt buộc giúp phát hiện lỗi mà tổng tiền không nhìn thấy.

Ca E độc lập có hai chứng từ hợp lệ khác khóa, cùng customer, cùng currency và cùng số tiền 1000. Sau khi bỏ khóa để chỉ chiếu `region,currency,amount`, DISTINCT gộp hai dòng thành một. Tổng từ 2000 thành 1000. `SUM(DISTINCT amount)` cũng không biết hai số 1000 thuộc hai chứng từ hợp lệ; nó không phải cách sửa fan-out.

Một ca bù trừ khác có +100 và -100 VND. Nhân cả hai dòng đôi lên vẫn cho tổng ròng 0, dù số dòng từ 2 lên 4. Vì vậy cần count vật lý, số khóa phân biệt, multiplicity từng fact, tổng có dấu và có thể tổng trị tuyệt đối phục vụ chẩn đoán. Tổng trị tuyệt đối không thay thế đối chiếu khóa/payload; nó chỉ thêm một tín hiệu.

## 5. Quan hệ nhiều-nhiều hợp lệ cần định nghĩa cách đọc measure

### 5.1 Một nhãn có nhiều chứng từ, một chứng từ có nhiều nhãn

Lấy riêng F01/F02 của VN10/C01. Hai dòng có tổng VND 1200000. Một bridge gán khách hàng C01 vào hai nhóm:

| Bridge row | customer | tag | weightBps |
|---|---|---|---:|
| B01 | C01 | VIP | 6000 |
| B02 | C01 | ONLINE | 4000 |

Các trường system/client/company vẫn phải có trong bridge; bảng rút gọn chỉ để trình bày. Mỗi dòng fact khớp hai dòng bridge, và mỗi dòng bridge khớp hai dòng fact. Join có 4 dòng. Nếu mang nguyên amount fact vào từng nhóm rồi cộng qua mọi nhóm, tổng là 2400000, gấp đôi nguồn.

Đây không nhất thiết là lỗi nếu chỉ tiêu được định nghĩa là “doanh thu có gắn từng nhãn” và một khoản tiền được phép xuất hiện ở nhiều nhãn. Khi ấy tổng các nhãn **không cộng được** thành tổng công ty. Phải ghi rõ tính không cộng được và không dùng subtotal nhiều nhãn như doanh thu duy nhất.

Nếu sản phẩm yêu cầu phân bổ để tổng các nhóm bằng doanh thu, fixture này dùng trọng số basis points: VIP 60%, ONLINE 40%. Phân bổ cho từng dòng fact tạo VIP 720000, ONLINE 480000, cộng lại 1200000. Đây là quy tắc học tập đã được chọn, không phải hành vi tự động của Datasphere và không phải tỷ lệ mặc định của khách hàng SAP.

### 5.2 Cổng kiểm soát trước phân bổ

- Bridge duy nhất theo grain customer + tag + phạm vi hiệu lực được chọn.
- Trọng số hợp lệ, không âm, không vượt 10000 trong hợp đồng này.
- Tổng trọng số cho mỗi customer trong phạm vi là 10000, không chỉ tổng toàn bridge.
- Mỗi fact được phân bổ đúng một lần theo mỗi quan hệ bridge hợp lệ.
- Phân bổ giữ company và currency; không trộn VND/USD.
- Có chính sách cho khách hàng không có bridge: HOLD, nhóm chưa phân bổ, hay nhánh khác đã được phê duyệt.
- Có quy tắc làm tròn và phân bổ phần dư theo dòng chứng từ khi phép nhân không chia hết.

Các số của fixture chia hết nên oracle không làm tròn. Nó chủ động báo lỗi nếu phải chia lẻ, thay vì tự chọn quy tắc tài chính. Trong sản phẩm thật, tổng các dòng phân bổ sau làm tròn phải trở lại đúng amount gốc theo đơn vị nhỏ nhất; không sửa phần chênh bằng cách thay amount nguồn.

Một cách khác là dùng phép kiểm tồn tại để chọn các fact có ít nhất một quan hệ phù hợp rồi trả mỗi fact đúng một lần. Đó là yêu cầu “có thuộc nhóm hay không”, không phải yêu cầu lấy mọi thuộc tính bridge. Không thay thế hai yêu cầu bằng nhau chỉ để kết quả có count đẹp.

### 5.3 Không ghép thẳng hai fact khác grain chỉ vì có customer

Một bảng dòng hóa đơn có hai dòng C01 và một bảng dòng thanh toán có ba dòng C01 sẽ sinh sáu cặp nếu ghép chỉ theo customer. Tổng hóa đơn có thể lặp ba lần, tổng thanh toán lặp hai lần. Chọn cardinality “nhiều-nhiều” chỉ mô tả sự thật này, không làm hai measure trở nên cộng được.

Trước tiên xác định sản phẩm cần so dư nợ ở grain nào, dùng khóa liên kết nghiệp vụ nào, và có quan hệ phân bổ nào thực sự nối thanh toán với hóa đơn. Nếu chỉ cần so hai tổng độc lập theo company/customer/currency/kỳ, có thể tổng hợp riêng mỗi phía về cùng grain trước khi nối. Nhưng cách đó không chứng minh khoản thanh toán cụ thể đã tất toán hóa đơn cụ thể; không trình bày kết quả tổng hợp như một quan hệ đối trừ chi tiết.

## 6. Tính duy nhất còn có điều kiện thời gian, ngôn ngữ và trạng thái

### 6.1 Hai bản ghi lịch sử không phải lúc nào cũng là trùng lỗi

Xét một ca độc lập, **không cộng dồn** với C_C17_RAW: tham chiếu C01/VN10 có phiên bản T01 hiệu lực `[2026-11-01, 2026-12-15)` và T02 hiệu lực `[2026-12-15, 2027-01-01)`. Bài dùng khoảng nửa mở: gồm ngày đầu, không gồm ngày cuối. F01 ngày 05/12 phải nhận T01; F02 ngày 20/12 nhận T02. Một chứng từ đúng ngày 15/12 chỉ nhận T02.

Nếu chỉ ghép customer mà không có mốc hiệu lực, cả F01/F02 đều có hai đối tác. Nếu chọn “bản mới nhất hiện nay”, F01 có thể bị đổi phân loại lịch sử dù sản phẩm cần phân loại tại ngày ghi sổ. Ngược lại, báo cáo theo cơ cấu hiện tại có thể chủ động dùng một snapshot hiện tại; khi đó phải đặt tên đúng yêu cầu đó.

Một phiên bản T03 có khoảng `[2026-12-01, 2026-12-25)` sẽ chồng lên hai khoảng trên. F01 và F02 đều có hai đối tác. Không giải quyết bằng cách đổi thứ tự đọc bảng. Phép kiểm cần tìm overlap, gap và số match tại ngày từng fact; `validFrom <= postingDate AND postingDate < validTo` là quy tắc logic của ca này, không khẳng định mọi graphical editor đều cung cấp một loại temporal join tương ứng.

### 6.2 Ngôn ngữ và loại vai trò cũng là chiều của grain

Bảng text có customer C01, ngôn ngữ VI và EN là hai dòng hợp lệ nếu grain gồm ngôn ngữ. Join chỉ customer tạo fan-out. Nếu sản phẩm cần một ngôn ngữ giao diện, filter ngôn ngữ hoặc quy tắc fallback phải được xác định trước và chứng minh tối đa một dòng còn lại cho mỗi khóa.

Fallback không có nghĩa “ghép cả VI lẫn EN rồi DISTINCT”. Cần nêu thứ tự ưu tiên, khi nào dùng ngôn ngữ dự phòng và khi nào báo thiếu. Nếu một khách hàng có hai vai trò bán hàng, thêm role vào predicate chỉ đúng khi role đó thật sự nằm trong khóa nghiệp vụ của quan hệ cần dùng; không tự thêm cột chỉ để làm mỗi dòng khác nhau.

### 6.3 Bằng chứng một lần không đủ cho mọi kỳ

Một ảnh hiện tại có thể không có trùng, nhưng lần nạp sau thêm ngôn ngữ, tổ chức bán hàng hoặc phiên bản mới làm giả định hỏng. Kiểm lại các ràng buộc cardinality ở thời điểm thay đổi schema, predicate, nguồn, filter hoặc quy tắc hiệu lực. Đừng chỉ đo trên một khách hàng mẫu rồi ghi “đã kiểm toàn bộ”.

Tài liệu HANA nhấn mạnh cardinality suy từ dữ liệu hiện tại có thể không còn đúng khi dữ liệu thay đổi. Đây là lý do thiết kế cần cả hợp đồng dài hạn lẫn phép đo tại ảnh cụ thể, thay vì lấy một lần preview làm ràng buộc nghiệp vụ vĩnh viễn. [SAP HANA Cloud: Create Joins](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/create-joins).

## 7. Oracle trong bộ nhớ: kiểm cặp, multiplicity và tiền tệ

Đọc bảng kỳ vọng trước rồi mới chạy đoạn mã. Mã tự chứa dưới đây không tải thư viện, không gọi mạng, không đọc/ghi file và không tạo kết nối. Nó dùng số nguyên trong miền an toàn của JavaScript, mô phỏng so bằng có NULL cho fixture, không mô phỏng optimizer hay toàn bộ SQL ba trị.

Các hàm trả kết quả mới, không sửa mảng đầu vào. `sumFacts` chỉ cộng phía fact thực sự hiện diện, tách currency. `audit` kiểm multiplicity từng khóa fact và đối tác kỳ vọng, nên nhận ra ca NULL bị ghép sai dù count và tổng không đổi. Ca bridge và ca lịch sử là các bài toán độc lập, không ghi đè baseline.

```javascript
'use strict';
const assert = (ok, message) => { if (!ok) throw new Error(message); };
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const eq = (a,b) => a !== null && b !== null && a === b;
const factFields = ['system','client','ledger','company','fiscalYear','document','item'];
const keyFields = ['system','client','company','customer'];
const fkey = f => JSON.stringify(factFields.map(k => f[k]));
const ckey = c => JSON.stringify(keyFields.map(k => c[k]));
const context = {system:'S4_LAB',client:'100',ledger:'0L',fiscalYear:'2026'};
const data = [
 ['F01','VN10','000100','001','C01','2026-12-05','VND',1000000],
 ['F02','VN10','000100','002','C01','2026-12-20','VND',200000],
 ['F03','VN10','000200','001','C02','2026-12-06','VND',-100000],
 ['F04','VN10','000300','001','C03','2026-12-07','USD',10000],
 ['F05','VN10','000400','001','C04','2026-12-08','USD',0],
 ['F06','VN10','000500','001',null,'2026-12-09','VND',300000],
 ['F07','VN10','000600','001','C99','2026-12-10','VND',50000],
 ['F08','VN20','000700','001','C01','2026-12-11','VND',400000]
];
const facts = data.map(([rowId,company,document,item,customer,postingDate,currency,signedMinor]) =>
 ({...context,rowId,company,document,item,customer,postingDate,currency,signedMinor}));
const masterData = [
 ['M01','VN10','C01','NORTH'], ['M02','VN10','C02','SOUTH'],
 ['M03','VN10','C03','EXPORT'], ['M04','VN10','C04','DOMESTIC'],
 ['M05','VN20','C01','CENTRAL'], ['M06','VN10','C77','UNUSED'],
 ['M07','VN10',null,'INVALID_KEY']
];
const master = masterData.map(([rowId,company,customer,region]) =>
 ({system:'S4_LAB',client:'100',rowId,company,customer,region}));
const match = (f,c) => keyFields.every(k => eq(f[k],c[k]));
function join(left,right,predicate,type='left') {
 assert(['inner','left','right','full','cross'].includes(type),'JOIN_TYPE');
 const out = [], used = new Set();
 left.forEach(l => {
   let count = 0;
   right.forEach((r,i) => {
     if (type === 'cross' || predicate(l,r)) {
       out.push({l,r}); used.add(i); count++;
     }
   });
   if (count === 0 && (type === 'left' || type === 'full')) out.push({l,r:null});
 });
 if (type === 'right' || type === 'full') right.forEach((r,i) => {
   if (!used.has(i)) out.push({l:null,r});
 });
 return out;
}
function sumFacts(rows) {
 const sums = {VND:0,USD:0};
 rows.forEach(({l}) => {
   if (!l) return;
   assert(Object.hasOwn(sums,l.currency),'UNEXPECTED_CURRENCY');
   assert(Number.isSafeInteger(l.signedMinor),'INVALID_AMOUNT');
   sums[l.currency] += l.signedMinor;
   assert(Number.isSafeInteger(sums[l.currency]),'UNSAFE_SUM');
 });
 return sums;
}
const expectedPartner = {
 F01:'M01',F02:'M01',F03:'M02',F04:'M03',F05:'M04',F06:null,F07:null,F08:'M05'
};
function audit(rows) {
 const multiplicity = new Map(facts.map(f => [fkey(f),0]));
 const wrongPairs = [];
 rows.forEach(({l,r}) => {
   if (!l) return;
   const k = fkey(l);
   assert(multiplicity.has(k),'EXTRA_FACT_KEY');
   multiplicity.set(k,multiplicity.get(k)+1);
   if ((r ? r.rowId : null) !== expectedPartner[l.rowId]) wrongPairs.push(l.rowId);
 });
 return {
   missing:[...multiplicity].filter(([,n]) => n === 0).length,
   extraCopies:[...multiplicity].reduce((s,[,n]) => s+Math.max(0,n-1),0),
   wrongPairs:wrongPairs.length,
   unmatched:rows.filter(x => x.l && !x.r).length,
   maxCopies:Math.max(...multiplicity.values())
 };
}
const baselineExpected = {
 inner:[6,1500000,10000],left:[8,1850000,10000],right:[8,1500000,10000],
 full:[10,1850000,10000],cross:[56,12950000,70000]
};
const summary = {};
for (const type of Object.keys(baselineExpected)) {
 const rows = join(facts,master,match,type), s = sumFacts(rows);
 summary[type] = [rows.length,s.VND,s.USD];
 assert(same(summary[type],baselineExpected[type]),'BASELINE_'+type);
}
const left = join(facts,master,match);
assert(same(audit(left),{missing:0,extraCopies:0,wrongPairs:0,unmatched:2,maxCopies:1}),
 'LEFT_AUDIT');
assert(new Set(facts.map(fkey)).size === 8,'FACT_KEYS');
const validMaster = master.filter(c => keyFields.every(k => c[k] !== null));
assert(master.length-validMaster.length === 1,'RIGHT_INVALID_KEY');
assert(new Set(validMaster.map(ckey)).size === validMaster.length,'RIGHT_UNIQUENESS');
assert(join(facts,validMaster,match,'full').length === 9,'CLEAN_FULL');
assert(join(facts,validMaster,match,'cross').length === 48,'CLEAN_CROSS');
const noCompany = (f,c) => ['system','client','customer'].every(k => eq(f[k],c[k]));
const a = join(facts,master,noCompany);
assert(a.length === 11 && sumFacts(a).VND === 3450000,'A_NO_COMPANY');
assert(a.filter(({l,r}) => r && l.company !== r.company).length === 3,'A_CROSS_COMPANY');
assert(audit(a).extraCopies === 3,'A_GRAIN');
const duplicate = [...master,{...master[0],rowId:'M08',region:'NORTH_COPY'}];
const b = join(facts,duplicate,match);
assert(b.length === 10 && sumFacts(b).VND === 3050000,'B_DUPLICATE');
assert(audit(b).extraCopies === 2 && audit(b).maxCopies === 2,'B_MULTIPLICITY');
const badNullMatch = (f,c) => ['system','client','company'].every(k => eq(f[k],c[k])) &&
 ((f.customer === null && c.customer === null) || eq(f.customer,c.customer));
const c = join(facts,master,badNullMatch);
assert(c.length === 8 && same(sumFacts(c),sumFacts(left)),'C_COUNTS_EQUAL');
assert(audit(c).wrongPairs === 1 && audit(c).unmatched === 1,'C_FALSE_MATCH');
const preNorth = join(facts,master.filter(c => c.region === 'NORTH'),match);
const postNorth = left.filter(x => x.r && x.r.region === 'NORTH');
assert(preNorth.length === 8 && postNorth.length === 2,'FILTER_PLACEMENT');
assert(sumFacts(postNorth).VND === 1200000,'FILTER_TOTAL');
const d = left.filter(x => x.l.rowId !== 'F05');
assert(d.length === 7 && same(sumFacts(d),sumFacts(left)) && audit(d).missing === 1,'D_ZERO');
const equalDocuments = [{id:'P1',region:'N',currency:'VND',amount:1000},
 {id:'P2',region:'N',currency:'VND',amount:1000}];
const projection = equalDocuments.map(({region,currency,amount}) => ({region,currency,amount}));
assert(new Set(projection.map(x => JSON.stringify(x))).size === 1,'E_DISTINCT_LOSS');
assert(equalDocuments.reduce((s,x) => s+x.amount,0) === 2000,'E_VALID_TOTAL');
const offset = [100,-100], offsetDoubled = offset.flatMap(x => [x,x]);
assert(offsetDoubled.length === 4 && offsetDoubled.reduce((s,x) => s+x,0) === 0,'OFFSET');
const c01 = facts.filter(f => f.company === 'VN10' && f.customer === 'C01');
const bridge = [
 {system:'S4_LAB',client:'100',company:'VN10',customer:'C01',tag:'VIP',weightBps:6000},
 {system:'S4_LAB',client:'100',company:'VN10',customer:'C01',tag:'ONLINE',weightBps:4000}
];
function allocate(fs,bs) {
 const totals = {}, detail = [];
 fs.forEach(f => {
   const matches = bs.filter(b => match(f,b));
   assert(matches.length > 0,'NO_BRIDGE');
   assert(new Set(matches.map(b => b.tag)).size === matches.length,'DUPLICATE_TAG');
   assert(matches.every(b => Number.isInteger(b.weightBps) && b.weightBps >= 0 && b.weightBps <= 10000),
     'BAD_WEIGHT');
   assert(matches.reduce((s,b) => s+b.weightBps,0) === 10000,'WEIGHTS_NOT_10000');
   matches.forEach(b => {
     const product = f.signedMinor*b.weightBps;
     assert(Number.isSafeInteger(product) && product%10000 === 0,'ROUNDING_POLICY_REQUIRED');
     const amount = product/10000, k = b.tag+'/'+f.currency;
     totals[k] = (totals[k] || 0)+amount;
     detail.push({factKey:fkey(f),tag:b.tag,currency:f.currency,amount});
   });
 });
 return {totals,detail};
}
const rawBridge = join(c01,bridge,match,'inner');
assert(rawBridge.length === 4 && sumFacts(rawBridge).VND === 2400000,'BRIDGE_FANOUT');
const allocated = allocate(c01,bridge);
assert(same(allocated.totals,{'VIP/VND':720000,'ONLINE/VND':480000}),'ALLOCATION_TOTALS');
for (const f of c01) assert(allocated.detail.filter(x => x.factKey === fkey(f))
 .reduce((s,x) => s+x.amount,0) === f.signedMinor,'ALLOCATION_PER_FACT');
const temporal = [
 {...master[0],rowId:'T01',validFrom:'2026-11-01',validTo:'2026-12-15'},
 {...master[0],rowId:'T02',validFrom:'2026-12-15',validTo:'2027-01-01'}
];
const temporalMatch = (f,r) => match(f,r) && r.validFrom <= f.postingDate && f.postingDate < r.validTo;
const hist = join(c01,temporal,temporalMatch,'left');
assert(same(hist.map(x => [x.l.rowId,x.r.rowId]),[['F01','T01'],['F02','T02']]),'HISTORY');
const boundary = {...c01[0],postingDate:'2026-12-15'};
assert(join([boundary],temporal,temporalMatch).length === 1 &&
 join([boundary],temporal,temporalMatch)[0].r.rowId === 'T02','HALF_OPEN');
const overlap = [...temporal,{...master[0],rowId:'T03',validFrom:'2026-12-01',validTo:'2026-12-25'}];
assert(join(c01,overlap,temporalMatch).length === 4,'OVERLAP_FANOUT');
function mustFail(fn,expected) {
 let message = null; try { fn(); } catch (e) { message = e.message; }
 assert(message === expected,'NEGATIVE_EXPECTED_'+expected+'_GOT_'+message);
}
mustFail(() => allocate(c01,[{...bridge[0],weightBps:5000},bridge[1]]),'WEIGHTS_NOT_10000');
mustFail(() => allocate(c01,[bridge[0],bridge[0]]),'DUPLICATE_TAG');
mustFail(() => allocate(c01,[{...bridge[0],weightBps:-1},bridge[1]]),'BAD_WEIGHT');
mustFail(() => allocate(c01,[]),'NO_BRIDGE');
mustFail(() => allocate([{...c01[0],signedMinor:1}],bridge),'ROUNDING_POLICY_REQUIRED');
assert(same(sumFacts(left),{VND:1850000,USD:10000}),'BASELINE_UNCHANGED');
console.log(JSON.stringify({baseline:summary,leftAudit:audit(left),
 noCompany:audit(a),duplicate:audit(b),badNull:audit(c),allocation:allocated.totals}));
console.log('ALL_SYNTHETIC_JOIN_ASSERTIONS_PASSED');
```

### 7.1 Cách đọc kết quả mà không tin mù vào oracle

Dòng cuối chỉ được in khi các assertion đều qua. Kết quả đầu chứa bảng baseline và các thống kê audit. Hãy đối chiếu tối thiểu các phép tính độc lập:

- Left chuẩn: 8 dòng; missing=0; extraCopies=0; wrongPairs=0; unmatched=2.
- Bỏ company: extraCopies=3, tổng VND tăng 1600000; các đối tác sai là ba cặp xuyên công ty.
- Thêm M08: extraCopies=2, tổng VND tăng 1200000; F01/F02 mỗi khóa xuất hiện hai lần.
- Ghép NULL sai: wrongPairs=1, unmatched=1, mặc dù count và hai tổng không đổi.
- Bridge chưa phân bổ: 4 dòng và VND 2400000; sau phân bổ VIP/ONLINE là 720000/480000.
- Lịch sử: F01–T01, F02–T02; ngày biên chỉ chọn T02; thêm overlap cho 4 cặp.

Oracle này không kiểm được locking, độ bền, bản triển khai, optimizer pruning, quyền truy cập hay sự nhất quán snapshot trong tenant. Hàm `audit` dùng các đối tác kỳ vọng của riêng baseline; nó không phải bộ đánh giá tổng quát cho mọi view. Đặc biệt, không dùng `wrongPairs` của audit này để kết luận ca temporal sai vì T01/T02 cố ý khác M01; ca temporal đã có kỳ vọng độc lập.

### 7.2 Tự tạo thêm biến thể nhưng giữ ca độc lập

Khi thử một lỗi mới, bắt đầu từ baseline hoặc nêu rõ toàn bộ các lỗi được cộng dồn. Nếu vừa bỏ company vừa thêm M08 mà vẫn dùng kỳ vọng 11 dòng của ca A, bạn đang kiểm một bài toán khác. Lưu tên ca, đầu vào và predicate cùng kết quả.

Có thể thêm một fact khác khóa nhưng cùng amount để kiểm DISTINCT; thêm một dòng phải không dùng tới để kiểm Right/Full; hoặc đưa ngày biên vào ca temporal. Không thêm dữ liệu khách hàng thật. Không thay expected thành actual chỉ để assertion qua; người học phải giải thích được vì sao expected mới là yêu cầu đúng.

## 8. Chuyển phép kiểm thành kế hoạch kiểm chứng view Datasphere

### 8.1 Lập phiếu cho từng node quan trọng

Trong một mô hình thật được phép đọc, phiếu nên ghi tên nguồn trái/phải, phiên bản định nghĩa, phạm vi ngày/công ty/currency, toàn bộ predicate, vị trí filter, loại join và cardinality đang khai báo. Sau đó ghi số dòng, grain, tập khóa không khớp và phân bố match tại node trước/sau join. Không lấy số dòng của output đã aggregate để thay số dòng tại join chi tiết.

SAP phân biệt lưu định nghĩa thiết kế với tạo phiên bản runtime khi deploy. Vì vậy bằng chứng phải nói đang preview thiết kế nào hay đọc runtime nào; không ghép ảnh màn hình draft mới với số liệu runtime cũ để kết luận một cấu hình đã được kiểm. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md).

Đây chỉ là kế hoạch kiểm chứng. Bài học không yêu cầu deploy, import từ connection hay thay quyền để có dữ liệu. Nếu người đọc chỉ có quyền xem output, hãy ghi phần node trung gian chưa quan sát được và nhờ người có quyền cung cấp bằng chứng trong phạm vi được duyệt; không bật Expose for Consumption như một cách lách hạn chế kiểm tra.

### 8.2 Mẫu SQL chỉ đọc cho người thiết kế kế hoạch

Các tên `SYN_FACT` và `SYN_CUSTOMER` là tên minh họa chưa được tạo. Không chạy mẫu này trên một schema bất kỳ. Cần map tên/kiểu cột, phạm vi, ảnh dữ liệu và quyền hợp lệ trước khi một người có thẩm quyền áp dụng. Trong chương trình học hiện tại, chỉ đọc và so với fixture trong bộ nhớ.

```sql
-- Tách lỗi khóa trước khi đo tính duy nhất của candidate master.
SELECT "ROW_ID", "SYSTEM_ID", "CLIENT_ID", "COMPANY", "CUSTOMER"
FROM "SYN_CUSTOMER"
WHERE "SYSTEM_ID" IS NULL OR "CLIENT_ID" IS NULL
   OR "COMPANY" IS NULL OR "CUSTOMER" IS NULL;

-- Đo các nhóm trùng trên đầy đủ khóa dự kiến, không chỉ CUSTOMER.
SELECT "SYSTEM_ID", "CLIENT_ID", "COMPANY", "CUSTOMER", COUNT(*) AS "N"
FROM "SYN_CUSTOMER"
WHERE "SYSTEM_ID" IS NOT NULL AND "CLIENT_ID" IS NOT NULL
  AND "COMPANY" IS NOT NULL AND "CUSTOMER" IS NOT NULL
GROUP BY "SYSTEM_ID", "CLIENT_ID", "COMPANY", "CUSTOMER"
HAVING COUNT(*) > 1;

-- ROW_ID bên phải là marker riêng, bắt buộc khác NULL trong hợp đồng mẫu.
-- COUNT(r.ROW_ID)=0 phát hiện fact không có đối tác; COUNT(*) sẽ là 1
-- trên dòng bù NULL của Left và không dùng thay cho số match.
SELECT f."SYSTEM_ID", f."CLIENT_ID", f."LEDGER", f."COMPANY",
       f."FISCAL_YEAR", f."DOCUMENT", f."ITEM", COUNT(r."ROW_ID") AS "MATCHES"
FROM "SYN_FACT" f
LEFT JOIN "SYN_CUSTOMER" r
  ON f."SYSTEM_ID" = r."SYSTEM_ID" AND f."CLIENT_ID" = r."CLIENT_ID"
 AND f."COMPANY" = r."COMPANY" AND f."CUSTOMER" = r."CUSTOMER"
GROUP BY f."SYSTEM_ID", f."CLIENT_ID", f."LEDGER", f."COMPANY",
         f."FISCAL_YEAR", f."DOCUMENT", f."ITEM"
HAVING COUNT(r."ROW_ID") <> 1;
```

Mẫu cuối giả định grain fact đã được kiểm duy nhất; nếu bản thân fact trùng khóa, phép GROUP BY có thể cộng số match của nhiều dòng vật lý. Do đó phải kiểm nguồn fact trước, hoặc giữ một marker dòng vật lý đáng tin cậy để chẩn đoán. Không dùng nhãn tự sinh không ổn định làm khóa nghiệp vụ lâu dài.

Trong SQL, `COUNT(*)` đếm dòng và `COUNT(cột)` bỏ NULL; cần hiểu biểu thức thực tế của từng phép đo. Tài liệu Aggregation node của graphical view mô tả tùy chọn COUNT của node là đếm giá trị phân biệt. Vì thế không suy tên hiển thị COUNT ở UI chắc chắn tương đương câu SQL `COUNT(*)` trong mẫu. Xem SQL phát sinh và kiểm kết quả trên một ca có lặp/NULL. [SAP: Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md).

### 8.3 Thử projection và drill-down có chủ đích

Một cổng kiểm chứng tốt không chỉ mở output chi tiết một lần. Kế hoạch thử nên có ít nhất:

| Query shape | Điều cần so | Lỗi có thể lộ ra |
|---|---|---|
| Đủ khóa fact, khóa tham chiếu và marker | Cặp dòng, m(f), thiếu/thừa | Predicate sai, fan-out, unmatched |
| Chỉ khóa fact và amount | Tám khóa, multiplicity, payload | Join bị xử lý khác khi không yêu cầu thuộc tính phải |
| Tổng theo company/currency | So với nguồn fact cùng phạm vi | Nhân tiền hoặc mất fact theo công ty |
| Tổng thêm region | Nhóm chưa xác định và tổng cộng lại | Mất nhóm NULL, gán sai khách hàng, measure không cộng được |
| Filter theo một thuộc tính phải | Tập khóa trước/sau filter | Left biến thành tập chỉ matched |
| Ca thay dữ liệu tham chiếu có kiểm soát trong fixture | Dự đoán thay đổi count/measure | Giả định một-một chỉ đúng tình cờ trên mẫu ban đầu |

Nếu hai query shape cho tổng không nhất quán, trước hết kiểm định nghĩa chỉ tiêu, filter, ảnh dữ liệu và cardinality. Không suy rằng đã xác định nguyên nhân optimizer chỉ vì thấy sai khác; cần SQL/plan và bằng chứng runtime do người có quyền thu thập. Oracle của bài chỉ cung cấp chuẩn logic để so, không tái hiện kế hoạch thực thi của HANA.

## 9. Sản phẩm mẫu: hồ sơ nghiệm thu phép ghép LAB_JOIN_C17

### 9.1 Bối cảnh, đầu vào và chuỗi xử lý

Nhóm dữ liệu cần một lớp chi tiết bảo toàn mọi dòng chứng từ, rồi mới cân nhắc báo cáo theo region. Đầu vào là tám dòng F_C17, bảy dòng C_C17_RAW, predicate bốn trường ở mục 2 và oracle ở mục 7. Chưa có môi trường SAP được kiểm. Đầu ra giao nhận là bản kê cặp mong đợi, kết quả kiểm soát và biên bản bên dưới; không phải một view đã deploy.

Chuỗi đầu-cuối là: chốt grain và snapshot → kiểm khóa fact và candidate master → dự đoán sáu cặp matched cùng hai fact unmatched → mô phỏng Left → so đủ tám khóa/cặp/payload và tổng riêng currency → thử các ca sai độc lập → bàn giao PASS bảo toàn fact nhưng HOLD enrichment. M07 được ghi là lỗi tham chiếu thay vì lặng lẽ hợp thức hóa; RAW không bị đổi sang bộ sạch giữa phép đối chiếu.

### 9.2 Vì sao thiết kế như vậy?

| Quyết định thiết kế | Vì sao chọn | Bằng chứng trong sản phẩm |
|---|---|---|
| Giữ grain dòng chứng từ và dùng Left cho lớp bảo toàn | Hai fact chưa có khách hàng vẫn là chứng từ cần kiểm; Inner không đáp ứng sản phẩm này | Tám dòng/tám khóa, F06/F07 được giữ với đối tác NULL |
| Đối chiếu cặp và multiplicity trước khi tổng hợp | Sai NULL có thể không đổi count/tổng; bỏ company có thể nhân cùng một khóa | Ca C có wrongPairs=1; ca A có extraCopies=3 |
| Đo cả hai chiều và tách uniqueness khỏi coverage | M01 dùng bởi hai fact, còn F06/F07 thiếu đối tác; ảnh này không chứng minh một-một hay exact-one | Mỗi fact tối đa một master ở baseline; M01 khớp F01/F02 |
| Giữ cổng chất lượng và runtime độc lập | Một phép tính đúng không sửa M07, không cung cấp quyền hay bằng chứng optimizer của tenant | Biên bản có PASS, HOLD và NOT TESTED ở đúng từng cổng |

### 9.3 Biên bản hoàn chỉnh: PASS một cổng không xóa HOLD ở cổng khác

```text
Evidence: LAB_JOIN_C17 / SYNTHETIC_IN_MEMORY
Source fact: F_C17, 8 physical rows, 8 fact keys
Reference: C_C17_RAW, 7 rows; 1 invalid-key row (M07)
Predicate: system+client+company+customer equality, NULL not matching
Join: Left; no post-join filter; no DISTINCT
Expected pairs: F01-M01, F02-M01, F03-M02, F04-M03,
                F05-M04, F06-NULL, F07-NULL, F08-M05
Output: 8 rows; 8 keys; missing=0; extraCopies=0; wrongPairs=0
Control totals: VND=1850000; USD=10000 minor units
Unmatched facts: F06 (NULL customer), F07 (C99 absent)
Observed cardinality: many-to-one maximum; exact-one not met
Fact-preservation gate: PASS for this fixture
Customer-enrichment gate: HOLD pending approved missing-reference policy
Reference-quality finding: M07 invalid key, quarantine required
SAP runtime / optimizer / permissions: NOT TESTED
Publication: no release or tenant change performed
```

Biên bản cho biết đã chứng minh điều gì và chưa chứng minh điều gì. Nó không nói view SAP thật đã đạt. Nếu chủ dữ liệu cho phép hiển thị “chưa xác định” trong một báo cáo tổng công ty, quyết định đó phải gắn với đúng sản phẩm; nó không tự mở cổng chứng nhận báo cáo phân tích theo region hoặc cardinality EXACT ONE.

### 9.4 Tiêu chí nghiệm thu và nhánh ngoại lệ

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận |
|---|---|---|
| F_C17 và C_C17_RAW, cùng hợp đồng mục 2 | Left, predicate đủ bốn trường, không filter sau join hay DISTINCT | Tám dòng/tám khóa; missing=0, extraCopies=0, wrongPairs=0; VND1850000/USD10000 minor; PASS bảo toàn fact |
| Hai fact F06/F07 chưa có đối tác | Kiểm danh sách unmatched và ngữ nghĩa customer | Giữ hai fact cùng cờ thiếu; HOLD enrichment cho tới khi có chính sách đúng sản phẩm |
| Candidate master có M07 khóa NULL | Kiểm khóa trước cam kết cardinality | Ghi lỗi, quarantine theo hợp đồng; không ghép NULL thành một khách hàng hợp lệ |
| Chỉ đổi nhãn cardinality hoặc DISTINCT đầu ra | Chưa sửa predicate/nguồn gây nhiều match | Không coi đó là bằng chứng sửa đúng; phải đo lại cặp, multiplicity và query shape |
| Chưa có quan sát tenant hay phiên bản runtime | Đọc kết quả oracle và hồ sơ thiết kế | Chỉ kết luận mô phỏng; không ghi đã deploy, đo optimizer hoặc nghiệm thu SAP thật |

**Ngoại lệ cần bàn giao:** Nếu sản phẩm đổi thành chỉ lấy chứng từ NORTH đã phân loại, phải lập phạm vi đầu ra mới F01/F02 thay vì giữ tiêu chí tám fact rồi âm thầm lọc. Nếu nguồn thật không có snapshot hoặc không được phép đọc node trung gian, ghi phần chưa chứng minh và người cần cung cấp bằng chứng; không đổi expected, mở quyền hay chạy thử để vượt cổng. Với bridge hoặc lịch sử, dùng kỳ vọng riêng ở mục 5–6, không áp audit đối tác M01 cho T01/T02.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao kết luận không đủ | Bằng chứng và cách sửa cần có |
|---|---|---|
| Chọn MANY TO ONE vì đó là quan hệ mong muốn | Mong muốn không làm sạch nguồn và không chọn phiên bản | Đo match hai chiều, kiểm grain/khóa/phạm vi, xử lý ngoại lệ trước khi cam kết |
| Thấy tám khóa DISTINCT nên bỏ qua 11 dòng output | Ba bản sao theo grain vẫn có thể nhân tiền | Báo count vật lý, số khóa, multiplicity từng khóa và payload fact |
| Đổi Inner thành Left rồi coi là đã giữ đúng dữ liệu | Left giữ fact nhưng có thể nhân nhiều đối tác | Kiểm m(f)>1 và cặp đối tác, không chỉ missing |
| Bỏ công ty/client/năm vì mã trông giống nhau | Mã chỉ duy nhất trong miền định danh của nó | Dùng khóa nguồn đúng metadata được duyệt, giữ số 0 đầu và kiểm xuyên miền |
| Chọn bản mới nhất để bỏ mọi trùng | Có thể đổi phân loại lịch sử hoặc chọn sai vai trò | Chốt ngữ nghĩa thời gian/role/ngôn ngữ và quy tắc ưu tiên có căn cứ |
| COALESCE NULL cùng sentinel để join cho đủ | Ghép hai lỗi thiếu khóa thành một quan hệ giả | Giữ cờ thiếu khóa; unknown member phải có hợp đồng riêng |
| WHERE trên region sau Left mà vẫn tuyên bố bảo toàn fact | Filter loại các dòng không đạt, gồm dòng NULL | Đặt filter theo đúng yêu cầu, nêu tập đầu ra và đối chiếu tập khóa đó |
| DISTINCT sau khi bỏ khóa hoặc SUM(DISTINCT amount) | Có thể xóa hai chứng từ hợp lệ cùng tiền | Giữ grain; sửa predicate/nguồn hoặc phân bổ, không chữa count ở cuối |
| Chỉ so tổng ròng | Lặp bù trừ, mất dòng 0 và sai thuộc tính không đổi tổng | So hiện diện khóa, multiplicity, payload, dấu, currency và nhóm chiều |
| Khai báo EXACT ONE khi còn F06/F07 | Tối đa một không đồng nghĩa phải có một | Tách kiểm uniqueness với kiểm coverage; ghi tỷ lệ và danh sách unmatched |
| Cộng doanh thu qua mọi tag của bridge | Measure gốc xuất hiện ở nhiều membership | Ghi không cộng được hoặc dùng quy tắc phân bổ đã duyệt và kiểm per-fact |
| Đếm preview mẫu rồi xác nhận toàn nguồn | Mẫu không bao phủ trùng hiếm, ngày biên hay kỳ khác | Nêu phạm vi chưa chứng minh; lập phép kiểm toàn tập được phép tại ảnh tương ứng |

## Bài thực hành

Các bài dưới độc lập. Chỉ dùng bảng và oracle tổng hợp, không dùng tenant SAP thật. Nộp cả cách tính, không chỉ một số cuối.

### Bài 1. Chọn join theo sản phẩm

**Đầu vào:** Tám fact và bảy tham chiếu RAW. Sản phẩm A cần kiểm mọi dòng chứng từ, sản phẩm B cần danh sách tham chiếu chưa có phát sinh, sản phẩm C chỉ lấy chứng từ đã xác định region NORTH.

**Đầu ra:** Với mỗi sản phẩm, nêu loại join hoặc phép kiểm phù hợp, vị trí filter, tập khóa mong đợi, số dòng liên quan và cổng chất lượng còn thiếu. Phân biệt “giữ đủ fact” với “giữ đủ fact thuộc tập đã được chọn”.

### Bài 2. Tìm nguyên nhân tăng dòng

**Đầu vào:** Ca A bỏ company cho 11 dòng Left. Một người đề nghị đổi cardinality thành MANY TO ONE rồi dùng DISTINCT khóa fact ở output.

**Đầu ra:** Liệt kê các fact bị nhân, số cặp xuyên công ty, VND/USD sau join và phần tăng VND. Giải thích vì sao đề nghị trên không phục hồi thuộc tính region đúng; nêu phép kiểm cần chạy lại sau khi sửa predicate.

### Bài 3. Hai tổng không đổi nhưng vẫn sai

**Đầu vào:** Hai ca độc lập: C ghép NULL với NULL; D bỏ F05. Ngoài thay đổi được nêu, giữ nguyên baseline.

**Đầu ra:** So count, missing, extraCopies, wrongPairs và unmatched với baseline cho từng ca. Nêu ít nhất một cổng bắt được mỗi lỗi dù tổng tiền không đổi. Không cộng hai ca vào cùng kết quả.

### Bài 4. Một hay nhiều theo ngày nào?

**Đầu vào:** T01 `[2026-11-01,2026-12-15)`, T02 `[2026-12-15,2027-01-01)`, F01/F02 và chứng từ tại ngày 15/12. Sau đó thêm T03 `[2026-12-01,2026-12-25)` như một ca khác.

**Đầu ra:** Đối tác mong đợi cho ba ngày trước khi có T03; số match của F01/F02 sau khi có T03; quyết định về tính duy nhất và cách bàn giao ngoại lệ. Không tự chọn dòng cuối theo thứ tự.

### Bài 5. Bridge cộng được hay không?

**Đầu vào:** F01/F02, hai tag VIP/ONLINE và trọng số 6000/4000. Một biến thể riêng đổi VIP thành 5000, ONLINE giữ 4000.

**Đầu ra:** Tính số cặp, tổng raw khi join, tổng phân bổ mỗi tag và tổng per-fact. Với biến thể 9000, giải thích phải làm gì trước khi công bố chỉ tiêu và vì sao không tự chia lại 5/9–4/9.

### Bài 6. Viết biên bản không vượt bằng chứng

**Đầu vào:** Left chuẩn của fixture đạt bảo toàn fact, nhưng F06/F07 vẫn unmatched, M07 lỗi khóa và chưa có bất kỳ quan sát SAP runtime nào.

**Đầu ra:** Biên bản ngắn có phạm vi, predicate, grain, count/tổng, cardinality quan sát, ngoại lệ, kết luận từng cổng và phần chưa kiểm. Nêu bằng chứng nào còn cần trước khi một người được phép cân nhắc khai báo EXACT ONE cho một sản phẩm thật.

<details>
<summary>Gợi ý tự đối chiếu cho sáu bài thực hành</summary>

**Bài 1.** A: Left, không filter sau join làm loại fact; tám khóa/tám dòng, F06/F07 thiếu tham chiếu, M07 cần quarantine. B: anti-match phía phải trên predicate chuẩn; từ RAW có M06 và M07 nhưng phải phân loại riêng M06 không phát sinh và M07 lỗi khóa, không gọi cả hai là khách hàng hợp lệ. Có thể dùng Full/Right để quan sát rồi chọn marker fact NULL theo hợp đồng. C: lọc output matched region NORTH, F01/F02, hai dòng, VND 1200000; không tuyên bố sản phẩm C bao phủ toàn bộ tám fact.

**Bài 2.** F01/F02/F08 mỗi dòng khớp M01 và M05, ba cặp sai company. Left 11 dòng, VND 3450000, USD 10000; tăng VND 1600000. DISTINCT khóa chỉ có thể giấu việc một fact có hai region, không xác định region đúng. Phục hồi đủ predicate, kiểm lại tám cặp dự kiến, m(f), tổng và hai fact unmatched; không khai báo đúng chỉ bằng quan sát tổng.

**Bài 3.** C: count 8; missing=0, extraCopies=0, wrongPairs=1, unmatched=1 thay vì 2. Kiểm cặp F06–NULL kỳ vọng và chính sách khóa bắt lỗi. D: count 7; missing=1, extraCopies=0, wrongPairs=0, unmatched=2; kiểm hiện diện F05 bắt lỗi. Hai tổng của mỗi ca vẫn 1850000 VND/10000 USD minor. D không làm F06/F07 biến mất nên unmatched vẫn 2.

**Bài 4.** Trước overlap: F01→T01, F02→T02, ngày 15/12→T02. Sau thêm T03, F01 và F02 mỗi dòng có hai match, tổng bốn cặp. Giữ HOLD cổng duy nhất theo thời gian; cung cấp khóa, khoảng chồng và ngày fact bị ảnh hưởng cho chủ dữ liệu xác minh. Không biến khoảng nửa mở thành hai đầu cùng bao gồm để “sửa” biên, vì sẽ tự tạo trùng ngày 15/12.

**Bài 5.** Hai fact × hai tag = bốn cặp; raw VND 2400000. Phân bổ F01 VIP=600000/ONLINE=400000, F02 VIP=120000/ONLINE=80000; cộng tag VIP=720000, ONLINE=480000; mỗi fact trở lại amount gốc. Trọng số 5000+4000=9000 không đáp ứng hợp đồng, oracle báo WEIGHTS_NOT_10000. Giữ HOLD, yêu cầu quy tắc được duyệt; tự chuẩn hóa 5/9–4/9 là thay đổi quyết định phân bổ, không phải sửa lỗi kỹ thuật trung tính.

**Bài 6.** Biên bản có thể dựa mục 9.3: PASS bảo toàn tám fact tại LAB_JOIN_C17, HOLD enrichment, phát hiện M07 khóa lỗi, runtime NOT TESTED. MANY TO ONE tối đa phù hợp match của ảnh này; EXACT ONE chưa đúng vì F06/F07 không có đối tác. Trước cam kết thật cần hợp đồng domain/khóa/phạm vi, chính sách NULL, đầy đủ tham chiếu và hiệu lực, bằng chứng uniqueness/coverage trên tập được phép, định nghĩa/runtime được nối đúng phiên bản và kết quả nhiều query shape. Không ai có thể suy những bằng chứng đó từ oracle tổng hợp.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời trước khi mở đáp án; các câu này kiểm cách diễn giải và giới hạn bằng chứng, không thay thế bài thực hành có số liệu.

1. Vì sao nhãn MANY TO ONE không thể thay thế một predicate thiếu trường định danh, dù giao diện cho phép lưu mô hình?
2. Hai phát biểu “mỗi fact có tối đa một master” và “mọi fact có đúng một master” khác nhau ở cổng nào? MANY có bắt buộc ít nhất hai dòng không?
3. Vì sao COUNT(*) trên kết quả Left không đo được số đối tác của một fact unmatched? Marker nào cần có trong phép đếm khác?
4. Một query có thuộc tính phải và một query chỉ có measure cho kết quả khác nhau. Có thể kết luận ngay optimizer lỗi không, và cần giữ bằng chứng nào?
5. Tại sao một bản ghi tham chiếu khác ngôn ngữ hoặc khác kỳ hiệu lực chưa chắc là bản trùng lỗi? Điều gì quyết định grain đúng?
6. Phân biệt “không có master”, “master có thuộc tính region NULL” và “chủ động gán unknown member”. Vì sao không được hợp nhất cả ba chỉ để giảm ngoại lệ?
7. Khi hai fact khác grain cùng có customer, vì sao tổng hợp riêng về cùng grain có thể phục vụ đối chiếu tổng nhưng không chứng minh liên kết tất toán từng chứng từ?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

**Câu 1.** Cardinality mô tả số đối tác được cam kết, không bổ sung company/client hay chọn một trong hai region. Predicate vẫn ghép các cặp sai; phải phục hồi domain khóa đúng và đo cặp/multiplicity. Lưu được định nghĩa không chứng minh dữ liệu hoặc runtime đã đạt.

**Câu 2.** Phát biểu đầu là cổng tối đa/uniqueness; phát biểu sau thêm cổng tồn tại/coverage. ONE cho phép không có đối tác; EXACT ONE không cho phép thiếu trong phạm vi cam kết. MANY không hạn chế số match, nên cả 0, 1 và nhiều đều có thể xảy ra; không suy số thực đo từ tên nhãn.

**Câu 3.** Left tạo một dòng bù NULL khi không có đối tác, nên COUNT(*) vẫn là 1. Có thể đếm marker phía phải bảo đảm khác NULL như r.ROW_ID để 0 phản ánh không match; đồng thời fact phải duy nhất theo grain hoặc phép nhóm có thể cộng lẫn nhiều dòng fact.

**Câu 4.** Chưa thể. Phải chốt cùng ảnh/phạm vi, filter, định nghĩa measure và grain; giữ SQL sinh ra, projection và cardinality của từng query shape, rồi mới xin bằng chứng plan/runtime được phép. Oracle logic không tái hiện optimizer và không đủ để quy nguyên nhân cho join pruning.

**Câu 5.** Các dòng có thể hợp lệ nếu grain gồm language, role hay khoảng hiệu lực. Sản phẩm quyết định phân loại tại ngày ghi sổ hay cơ cấu hiện tại, ngôn ngữ nào và fallback nào; predicate/filter phải thể hiện yêu cầu đó. Chỉ sau khi chốt grain mới phân biệt phiên bản hợp lệ với hai dòng xung đột cùng hiệu lực.

**Câu 6.** Không master là không tìm thấy một dòng đối tác; region NULL có thể thuộc một master thật đã match; unknown member là một quy tắc gán riêng được duyệt. Marker hiện diện đối tác và cờ chất lượng phân biệt chúng. Hợp nhất sẽ biến thiếu nguồn hoặc thiếu thuộc tính thành quan hệ có vẻ hợp lệ và che trách nhiệm xử lý.

**Câu 7.** Customer không chỉ rõ thanh toán nào thuộc hóa đơn nào; ghép thẳng nhân các cặp. Tổng hợp riêng theo company/customer/currency/kỳ có thể tạo hai tổng so được mà không nhân measure, nhưng đã mất liên kết chi tiết. Muốn khẳng định tất toán từng chứng từ phải có khóa/liên hệ hoặc quy tắc phân bổ nghiệp vụ riêng được xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi, ảnh fact/tham chiếu, grain và mục đích sản phẩm được ghi đủ trước khi chọn join.
- [ ] Predicate chứa đủ miền định danh theo hợp đồng, giữ chuỗi/số 0 đầu; auto-mapping được kiểm ngữ nghĩa.
- [ ] Join type và vị trí filter nêu rõ tập fact cần giữ; không dùng Left như bảo đảm một dòng mỗi fact.
- [ ] Khóa fact duy nhất; khóa tham chiếu lỗi và nhóm trùng được báo riêng, không âm thầm đổi RAW sang bộ sạch.
- [ ] Đo số match cả hai chiều; phân biệt tính tối đa với coverage trước ONE/EXACT ONE.
- [ ] Baseline có tám khóa, sáu cặp matched, F06/F07 unmatched; M07 không ghép với NULL customer.
- [ ] Kiểm missing, extraCopies, wrongPairs và payload, bao gồm dòng 0 và các ca tổng không đổi.
- [ ] Tổng signedMinor tách currency và đơn vị, không dùng DISTINCT hay SUM(DISTINCT amount) để chữa fan-out.
- [ ] Bridge nêu measure cộng được hay không; phân bổ kiểm trọng số theo khách hàng và hồi tổng từng fact, có cổng làm tròn.
- [ ] Phiên bản hiệu lực/ngôn ngữ/role và ngày biên được xét; dữ liệu đổi thì kiểm lại cam kết cardinality.
- [ ] Bằng chứng gắn query shape, định nghĩa và phiên bản được kiểm; không trộn preview draft với runtime khác.
- [ ] Biên bản tách PASS bảo toàn, HOLD enrichment và runtime chưa kiểm; không lộ dữ liệu thật hay tự đổi quyền/deploy.

## 10. Tóm tắt cách ra quyết định

Bắt đầu bằng grain và mục đích sản phẩm, không bắt đầu bằng nhãn cardinality đẹp nhất. Chọn predicate đầy đủ, hiểu chính xác dòng nào loại join sẽ giữ, rồi đo số đối tác ở cả hai chiều. Kiểm count vật lý cùng khóa, cặp và payload; giữ riêng các tổng theo currency. Nếu đầu ra cố ý có nhiều dòng cho một fact, phải định nghĩa lại grain và tính cộng được của measure.

Khi thấy sai, sửa hợp đồng nguồn/predicate/phiên bản/phân bổ có căn cứ trước khi cân nhắc tối ưu. Không dùng cardinality, DISTINCT, bỏ dòng NULL hoặc đổi expected để che một quan hệ chưa được giải thích. Một kết luận tốt luôn nêu phạm vi và ngoại lệ: “đã bảo toàn fact ở ảnh này” hữu ích hơn một chữ PASS bao trùm cả dữ liệu chủ lẫn runtime chưa từng kiểm.

## Tài liệu tham khảo

Nguồn SAP chính thức được đối chiếu ngày **17/12/2026**. Các nguồn xác minh hành vi công cụ và ngữ nghĩa; fixture, số liệu, oracle, ngưỡng quyết định và biên bản trong bài là thiết kế học tập, không được SAP cung cấp như dữ liệu kiểm thử chuẩn. Khi áp dụng thật phải kiểm lại tài liệu đúng phiên bản/loại space và quyền được cấp.

1. [Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md): Join Type, Mappings, Cardinality và SQL preview trong Datasphere.
2. [SAP HANA Cloud SQL Reference: SELECT Statement](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html): ngữ nghĩa join và phân biệt ONE, EXACT ONE, MANY.
3. [Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/impact-of-incorrect-join-cardinality-settings): rủi ro cardinality sai khi tối ưu có join pruning.
4. [Create Joins, SAP HANA Cloud Modeling Guide](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/create-joins): phạm vi của đề xuất cardinality và nhu cầu xem lại khi dữ liệu đổi; đây không phải hướng dẫn dùng HANA modeler như Datasphere editor.
5. [Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md): nhóm cột, phép tổng hợp và ý nghĩa COUNT tại Aggregation node.
6. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): tách định nghĩa design-time khỏi phiên bản runtime khi lập bằng chứng.
