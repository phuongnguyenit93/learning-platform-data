# Định nghĩa khóa cùng các trường dữ liệu trong aDSO

> **Trọng tâm bài học:** Định nghĩa grain, khóa và hợp đồng trường của aDSO để giữ đúng danh tính dòng chứng từ qua các lần sửa đổi. **Nguyên tắc cốt lõi:** Tách khóa nghiệp vụ khỏi phiên bản và tọa độ tiếp nhận; kiểm từng khóa cùng payload, đồng thời giữ amount–currency và quantity–material–unit như những nhóm ngữ nghĩa không thể ghép tùy ý.

## Mục tiêu học tập

- Viết grain trạng thái hiện tại và phản bác khóa thiếu thành phần bằng các cặp va chạm cụ thể.
- Phân loại key fields, data fields, version, eventId và tọa độ vận chuyển theo vai trò của chúng.
- Lập hợp đồng trường giữ đúng namespace, số không đầu, kiểu, miền và chính sách thiếu dữ liệu.
- Tính số dòng, tiền theo currency và lượng theo material/unit trước, sau từng ảnh sửa đổi và sau replay.
- Kiểm chứng toàn dòng để phát hiện lỗi bù trừ, mất dòng zero, sai tham chiếu hoặc thay khóa dù tổng vẫn đúng.
- Bàn giao hồ sơ thiết kế có tiêu chí nghiệm thu và tách kết quả fixture khỏi metadata, quyền và runtime SAP chưa xác minh.

## 1. Khóa không chỉ giúp tìm một dòng

Một nhóm đưa dữ liệu chứng từ vào kho và thấy số dòng giảm sau xử lý. Họ nghi rằng hệ thống bỏ mất dữ liệu. Nhóm khác gặp tình huống ngược lại: số dòng liên tục tăng dù nghiệp vụ chỉ sửa trạng thái một chứng từ cũ. Cả hai hiện tượng đều có thể bắt đầu từ một quyết định rất nhỏ: **trường nào là khóa, trường nào là dữ liệu phụ thuộc vào khóa**.

Trong SAP Data Analytics, mục tiêu không phải là làm cho aDSO nhận được một tập cột. Mục tiêu là giữ đúng danh tính chứng từ, diễn giải đúng các lần thay đổi và cung cấp số liệu có thể đối chiếu về nguồn. Một thiết kế hợp lệ về kiểu dữ liệu vẫn có thể làm sai báo cáo nếu hai nghiệp vụ khác nhau bị gộp, hoặc một nghiệp vụ sửa đổi bị biến thành hai dòng hiện hành.

Bài này tập trung vào định nghĩa khóa và danh mục trường của aDSO trong chương **Lưu dữ liệu bằng aDSO**. Những lựa chọn về kiểu aDSO, nguồn và runtime phải được xem trong kiến trúc chung; ở đây dùng một mô hình trạng thái hiện tại theo khóa để làm rõ hệ quả của từng trường.

**Phạm vi thực hành:** các hệ thống LAB_A/LAB_B, chứng từ, trường, phiên bản và số liệu dưới đây đều do bài học tạo ra. Không có hệ SAP thật, endpoint, thông tin xác thực, RFC, SQL kết nối hay hướng dẫn vận hành. Mã chỉ làm việc với mảng, đối tượng và Map trong bộ nhớ. Không tạo, sửa, kích hoạt, nạp, xóa, transport hoặc công bố đối tượng SAP.

### 1.1. Ba câu hỏi phải trả lời trước danh sách cột

1. Một dòng thể hiện đối tượng nghiệp vụ nào, ở mức chi tiết nào?
2. Khi dữ liệu của dòng ấy thay đổi, điều gì cho biết đó vẫn là cùng một đối tượng?
3. Trường nào cần được thay thế cùng nhau để không tạo ra một tổ hợp giá trị chưa từng tồn tại ở nguồn?

Ví dụ, trạng thái OPEN đổi thành CLOSED có thể là thay đổi thuộc tính của cùng dòng chứng từ. Nếu đưa status vào khóa trạng thái hiện tại, OPEN và CLOSED trở thành hai danh tính khác nhau. Ngược lại, bỏ company khỏi khóa khi số chứng từ chỉ duy nhất trong một công ty có thể làm dòng của công ty này ghi đè dòng công ty kia.

Không kết luận bằng câu “khóa càng dài càng an toàn”. Khóa dài chứa thuộc tính biến động vẫn có thể sai. Cần một khóa **đủ để phân biệt và ổn định theo đúng grain đã chọn**.

### 1.2. Điểm tựa trong mô hình SAP

Với Standard DataStore Object, SAP phân biệt key fields và data fields; dữ liệu trong bảng active được tổ chức theo semantic key do người mô hình hóa xác định. Các characteristic không nằm trong khóa được cập nhật bằng ghi đè; hành vi của key figure còn phụ thuộc lựa chọn cập nhật. Vì vậy, vị trí một trường không chỉ là cách trình bày trong màn hình thiết kế. [SAP Learning — Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Trong bài, từ “khóa” nói đến khóa nghiệp vụ của tập trạng thái đích đã mô tả, trừ khi nêu rõ là khóa kỹ thuật hay định danh sự kiện. Không suy mô hình này áp dụng nguyên trạng cho mọi loại aDSO.

## 2. Viết grain bằng một câu có thể phản bác

Grain là lời cam kết một dòng đại diện cho điều gì. Nó phải đủ cụ thể để hai người có thể dùng cùng dữ liệu và đưa ra cùng quyết định về trùng hay khác dòng.

Một mô tả quá rộng:

> Một dòng là một chứng từ.

Mô tả này chưa nói rõ chứng từ có nhiều item không, số chứng từ có lặp giữa năm hay công ty không, và nguồn nào phát sinh nó.

Grain của fixture:

> Một dòng hiện hành là trạng thái mới nhất đã chấp nhận của một item chứng từ trong một nguồn, client, công ty, năm và ledger xác định.

Bảy thành phần khóa được chọn cho hợp đồng giả lập:

| Thứ tự | Trường | Ý nghĩa trong fixture | Ví dụ |
|---|---|---|---|
| 1 | source | Không gian định danh hệ nguồn tổng hợp | LAB_A |
| 2 | client | Phân vùng client của nguồn tổng hợp | 100 |
| 3 | company | Công ty sở hữu dòng chứng từ | 1000 |
| 4 | year | Năm định danh chứng từ | 2026 |
| 5 | document | Mã chứng từ giữ đủ số không đầu | 00008101 |
| 6 | item | Mã item giữ đủ số không đầu | 0010 |
| 7 | ledger | Vai trò ledger của dòng | 0L |

Đây không phải khóa SAP chuẩn áp dụng cho tất cả bảng hoặc DataSource. Có đối tượng không có ledger, có đối tượng cần thành phần khác như phiên bản kế hoạch hoặc lịch giao hàng. Phải xác định theo đối tượng nguồn thật và yêu cầu báo cáo thật, không sao chép bảy trường này như một công thức.

### 2.1. Trạng thái hiện tại khác lịch sử phiên bản

Trong mô hình hiện tại, version 1 và version 2 của cùng bảy thành phần K thuộc cùng một danh tính. version được giữ để kiểm tra thứ tự, nhưng không thuộc khóa nghiệp vụ trạng thái.

Nếu yêu cầu đổi thành “giữ từng phiên bản nguồn riêng”, grain đã đổi. Một tập lịch sử có thể dùng danh tính phiên bản bổ sung; khi ấy phải quy định cách chọn phiên bản hiện hành. Thêm version vào khóa mà vẫn gọi bảng là trạng thái hiện tại là mâu thuẫn thiết kế.

Tương tự, nếu cần snapshot theo ngày chốt, ngày snapshot có thể là một phần grain snapshot. Nhưng ngày ghi sổ của chứng từ không tự động trở thành ngày snapshot. Hai trường mang hai ý nghĩa khác nhau.

### 2.2. Phân biệt chi tiết nguồn với chi tiết báo cáo

Một báo cáo theo company và currency không có nghĩa khóa lưu trữ chỉ gồm company và currency. Báo cáo có thể tổng hợp nhiều item; kho vẫn cần giữ item để đối soát, xử lý sửa đổi và giải thích thành phần tổng.

Chiều ngược lại cũng quan trọng: nếu kho chủ ý chỉ giữ một tổng kỳ, không thể hứa truy ngược từng item chỉ bằng chính bảng tổng đó. Muốn truy vết phải có tầng chi tiết hoặc bảng đóng góp được thiết kế phù hợp.

Tài liệu SAP về mô hình chi tiết nhấn mạnh lựa chọn key fields xác định mức granularity, đồng thời yêu cầu phân biệt cách mô hình bằng fields và InfoObjects. Đây là lý do nên chốt mô tả dòng trước cấu trúc kỹ thuật. [SAP Learning — Create a Logical Data Model and a Detailed Data Model](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/create-a-logical-data-model-and-a-detailed-data-model)

## 3. Bốn loại định danh dễ bị trộn lẫn

| Loại định danh | Câu hỏi nó trả lời | Trong fixture | Không chứng minh được |
|---|---|---|---|
| Khóa nghiệp vụ K | Đây là trạng thái của item nào? | Bảy thành phần nêu trên | Sự kiện đến lần đầu hay phát lại |
| Phiên bản nguồn | Ảnh nào mới hơn trong hợp đồng lab? | version 1, 2 | Thứ tự SAP thật nếu nguồn không bảo đảm |
| Định danh sự kiện | Đây có phải cùng thông điệp thay đổi? | E1, E2 | Hai item có cùng danh tính nghiệp vụ |
| Tọa độ tiếp nhận kỹ thuật | Dòng được nhận ở lần/gói nào? | Không mô phỏng bằng mã SAP giả | Nghiệp vụ mới hay sửa đổi |

Inbound và change log của aDSO có định danh kỹ thuật theo request, package và record; bảng active của mô hình có semantic key do người dùng định nghĩa. Đừng đưa các tọa độ vận chuyển vào khóa nghiệp vụ chỉ để làm mỗi lần tải thành một dòng riêng. SAP cũng phân biệt giao diện truy cập được hỗ trợ với việc đọc trực tiếp các bảng vật lý. Bài này không truy cập bảng hay view thật nào. [SAP Learning — Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

### 3.1. Hai lần nhận không nhất thiết là hai nghiệp vụ

- E1 đến lần đầu: thay trạng thái của một K.
- E1 đến lại với cùng nội dung: không được làm thay đổi trạng thái lần nữa.
- E1 đến lại với nội dung khác: xung đột định danh sự kiện, không được âm thầm chọn một bản.
- E5 là một sự kiện mới của cùng K: có thể là sửa đổi hợp lệ nếu hợp đồng phiên bản thỏa mãn.

Phép so sánh chỉ bằng amount không phân biệt được các trường hợp này. Hai sự kiện hợp lệ có thể giữ nguyên amount nhưng đổi status. Hai item khác nhau cũng có thể có amount bằng nhau.

### 3.2. Phiên bản không phải giải pháp chung cho mọi nguồn

Fixture dùng số nguyên version tăng theo mỗi K. Đó là hàng rào học tập đã định nghĩa rõ, không phải tên trường SAP được bảo đảm tồn tại.

Trong dự án thật, phải có bằng chứng về thứ tự từ hợp đồng provider và luồng nạp. Nếu không có, “lấy bản đến sau” chỉ là một lựa chọn không có căn cứ. Không tự thêm timestamp nhận dữ liệu rồi coi nó là thời gian nghiệp vụ.

### 3.3. Từ câu hỏi nghiệp vụ tới phép kiểm trạng thái

```mermaid
flowchart TD
    A["Câu hỏi báo cáo và đối tượng nguồn"] --> B["Grain: một item hiện hành"]
    B --> C["K: source, client, company, year, document, item, ledger"]
    C --> D{"Đủ kiểu, miền và namespace?"}
    D -->|Không| H["HOLD: giữ bằng chứng lỗi, không đổi state"]
    D -->|Có| E["Data fields: amount-currency và quantity-material-unit"]
    E --> F["Bao sự kiện: eventId, kind và version"]
    F --> G{"Ảnh đầy đủ, thứ tự và replay hợp lệ?"}
    G -->|Không| H
    G -->|Có| I["Thay trạng thái theo K hoặc xóa tường minh"]
    I --> J["Snapshot: K và mọi data field"]
    J --> L["Đối chiếu expected độc lập và tổng đúng đơn vị"]
    L --> M["Biên bản: PASS fixture, SAP còn chưa xác minh"]
```

Sơ đồ mô tả quyết định trong bài, không phải luồng activation SAP. Nhánh HOLD giữ ảnh lỗi ngoài trạng thái được chấp nhận; nó không cho phép ghi log dữ liệu thật vô hạn hoặc mở thêm quyền xem. Tọa độ request có thể giúp truy vết lần nhận nhưng không đi vào K của mô hình hiện hành này.

## 4. Danh mục trường phải là hợp đồng, không chỉ danh sách tên

Mỗi trường nên có ít nhất: định nghĩa, vai trò K/data/control, miền giá trị, biểu diễn, quy tắc thiếu, quy tắc thay đổi và nguồn bằng chứng. Tên giống nhau không đủ để ánh xạ hai cột.

### 4.1. Từ điển trường của bài

| Trường | Vai trò | Biểu diễn trong mã lab | Quy tắc |
|---|---|---|---|
| source | K | Chuỗi LAB_A hoặc LAB_B | Không đổi khi sửa cùng K |
| client | K | Chuỗi ba chữ số | Không ép thành số |
| company | K | Chuỗi bốn chữ số | Không suy từ mô tả công ty |
| year | K | Chuỗi bốn chữ số | Chỉ là năm định danh lab |
| document | K | Chuỗi tám chữ số | Giữ số không đầu |
| item | K | Chuỗi bốn chữ số | Không nhận số 10 thay chuỗi 0010 |
| ledger | K | Chuỗi 0L hoặc 2L | Phân biệt hai vai trò ledger |
| amountMinor | Data | Số nguyên an toàn có dấu | Đi kèm currency |
| currency | Data | Chuỗi VND hoặc USD | Không nhận mảng hoặc String object |
| quantity | Data | Số nguyên an toàn có dấu | Đi kèm material và unit |
| material | Data | M01, M02, M03 hoặc M04 | Không phải khóa của dòng chứng từ |
| unit | Data | EA hoặc KG | Phải khớp miền material trong lab |
| status | Data | OPEN hoặc CLOSED | Được sửa mà không sinh K mới |
| version | Control/data | Số nguyên dương | Không đưa vào K hiện tại |

Bảng này mô tả đối tượng JavaScript. Nó không quyết định chính xác ABAP Dictionary type, độ dài của InfoObject hay scale của field aDSO thật. Việc ánh xạ kỹ thuật cần metadata nguồn/đích và tài liệu release.

### 4.2. Tại sao mã phải được giữ như mã

Mã 0010 và số 10 có thể hiển thị gần giống nhau nhưng không cùng biểu diễn. Chuyển mã sang số có thể:

- mất số không đầu;
- vượt miền số an toàn với mã dài;
- làm lẫn mã có chữ trong tương lai;
- khiến join với master data không còn cùng định dạng.

Không chữa bằng cách tự thêm số không cho mọi nguồn. Chỉ chuẩn hóa khi có quy tắc chính thức: độ dài, conversion routine, phân biệt hoa thường, khoảng trắng và trường hợp null. Cần giữ được dấu vết raw→canonical để giải thích vì sao hai giá trị được coi là bằng nhau.

Trong lab, hợp đồng đã cố định độ dài. 8101 và 10 bị từ chối, không tự chuyển thành 00008101 và 0010. Quyết định này giúp lỗi biểu diễn được nhìn thấy thay vì bị che bởi một quy tắc đoán.

### 4.3. Null, chuỗi rỗng và zero là ba thứ khác nhau

amountMinor=0 là số tiền hợp lệ. Nó không có nghĩa là thiếu amount. quantity=0 cũng hợp lệ. Một dòng zero còn có khóa, trạng thái và bằng chứng nguồn nên không được bỏ chỉ vì “không ảnh hưởng tổng”.

Ngược lại, currency rỗng không cho phép hiểu amount. Không thay tự động bằng VND chỉ vì đa số dòng đang dùng VND. Giá trị mặc định sai có thể tạo một tổng rất thuyết phục nhưng không còn phản ánh dữ liệu nguồn.

Với trường khóa, chính sách thiếu phải được xác định trước. Bài từ chối khóa thiếu hoặc sai kiểu. Không tạo một “khóa rỗng chung” cho nhiều chứng từ chưa rõ danh tính.

## 5. Fields và InfoObjects: chia sẻ ngữ nghĩa hay chỉ giữ cấu trúc

aDSO hỗ trợ mô hình bằng fields, InfoObjects hoặc kết hợp. Một field-based staging có thể phù hợp khi cần giữ cấu trúc nguồn; một đặc tính cần giá trị chủ dùng chung, text hoặc các quan hệ phân tích có thể cần InfoObject theo thiết kế. Đừng hiểu field-based là không cần quản trị ngữ nghĩa. [SAP Learning — Introducing DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/introducing-datastore-objects-advanced-_c3654f29-5291-4f8c-8d51-113884eeb6a6)

Các câu hỏi nên ghi vào hồ sơ lựa chọn:

| Câu hỏi | Hệ quả cần xem xét |
|---|---|
| Giá trị có được dùng chung giữa nhiều aDSO không? | Cần đồng nhất miền và cách hiểu, không chỉ đồng nhất tên |
| Có cần master data, text hoặc hierarchy trong phân tích không? | Đánh giá cách tích hợp InfoObject và lớp tiêu thụ |
| Muốn giữ nguyên mã raw hay đã harmonize? | Tách giá trị raw và canonical nếu cần; không ghi đè mất nguồn |
| Một mã có phụ thuộc mã tổ chức khác không? | Bảo toàn namespace/compounding cần thiết |
| Thuộc tính có thay đổi theo thời gian không? | Chốt lấy giá trị tại giao dịch hay tra master tại key date |
| Giá trị có nhạy cảm không? | Chỉ giữ trường cần dùng và kiểm soát quyền ở lớp phù hợp |

Không phải cứ đổi field thành InfoObject là khóa nghiệp vụ tự đúng. Nếu document chỉ duy nhất trong company/year/source, một InfoObject tên “Document” vẫn không tự thêm những thành phần bị thiếu.

### 5.1. Text không nên thay mã

Mô tả “Vật tư thường” có thể đổi, có thể trùng hoặc có nhiều ngôn ngữ. Nó không phải bằng chứng định danh M01. Nếu lưu text cùng fact để giữ ảnh tại giao dịch, cần ghi rõ đó là text snapshot, không phải text master hiện hành.

Với báo cáo, nên xác định rõ trường nào là mã dùng để liên kết, trường nào là nhãn hiển thị và trường nào là thuộc tính có thể lọc. Không dùng một nhãn hiển thị đã dịch làm khóa join.

### 5.2. Tách thuộc tính fact với thuộc tính master

material trong fixture là dữ liệu của dòng chứng từ, có thể được sửa theo hợp đồng lab. Một phân nhóm quản trị hiện tại của material lại có thể thuộc master data. Nếu báo cáo yêu cầu phân nhóm tại thời điểm phát sinh, phải mô tả chính sách lịch sử riêng.

Sự khác biệt này ảnh hưởng tới khóa gián tiếp: đưa phân nhóm hiện tại vào khóa fact có thể làm mỗi lần tổ chức lại danh mục sinh một dòng “mới”, dù chứng từ không đổi.

## 6. Số tiền luôn cần tham chiếu tiền tệ

amountMinor đứng một mình chỉ là một số nguyên. Trong fixture:

- VND dùng một đơn vị nguyên bằng một đồng trong lab.
- USD dùng một đơn vị nguyên bằng một cent trong lab.
- 2500 USD-minor có nghĩa 25,00 USD, không phải 2500 USD.
- Không áp quy ước lab này để đoán scale của trường SAP thực tế.

Một cặp amount–currency phải đi cùng nhau từ ánh xạ, lưu trữ tới đối chiếu. Nếu amount được ghi đè mà currency không cập nhật, trạng thái đích có thể chứa tổ hợp chưa từng tồn tại trong nguồn.

### 6.1. Kiểu dữ liệu và tham chiếu ngữ nghĩa là hai kiểm tra

Một trường số có đủ độ dài không chứng minh nó có đúng tham chiếu currency. Cũng không chứng minh hiển thị, chuyển đổi hay tổng hợp ở lớp báo cáo sẽ đúng.

Tài liệu SAP mô tả nhiều cách mô hình quan hệ key figure–currency/unit tùy mô hình fields hoặc InfoObjects, trong đó metadata tham chiếu là một phần cần xem xét. Với trường field-based, cần xác nhận cấu trúc và kiểu báo cáo phù hợp thay vì mặc định mọi cột số đều mang đủ ngữ nghĩa. Trang được tham chiếu thuộc **SAP BW/4HANA 2023 SPS00, Modeling User Guide for SAP BPC 11.1 (Embedded)**; dùng để tra nguyên tắc tham chiếu trong phạm vi đó, không suy rằng mọi release hoặc kịch bản field-based đều giống nhau. [SAP Help — Currency Translation and Unit Conversion](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/bee906ebf56041fcbe2a3fb0315ab495.html)

Trong bài không mô phỏng metadata BW, currency conversion hay decimal shifting của SAP. Chỉ kiểm hai điều: miền currency hợp lệ và tổng được tách theo currency.

### 6.2. Currency có nên nằm trong khóa không?

Không có đáp án chung. Hãy hỏi grain có cho phép cùng một item có nhiều vai trò tiền song song không.

- Nếu một dòng chứa một amount và một currency của vai trò tiền giao dịch, currency có thể là data field phụ thuộc K.
- Nếu nguồn biểu diễn mỗi vai trò tiền thành một dòng riêng, khóa cần thành phần phân biệt vai trò đó, có thể là currency type hoặc một chỉ dấu đúng hợp đồng.
- Nếu một item có nhiều amount columns cho nhiều vai trò, mỗi amount phải có tham chiếu tương ứng; không nhầm chúng là nhiều dòng.

Trong fixture chỉ có một vai trò tiền cho mỗi K. currency không thuộc K. Bài không cấp quyền đổi currency trong hệ thật và không khẳng định mọi nguồn cho phép sửa nó. Nếu hợp đồng nghiệp vụ coi đổi currency là bất thường, cần giữ lại để rà soát thay vì tự ghi đè.

### 6.3. Không suy tỷ giá từ số liệu

Tổng hợp 393000 VND và 3000 USD-minor không cho ra một tổng chung hợp lệ. Muốn quy đổi còn cần loại tỷ giá, ngày, cặp tiền, hướng đổi, scale, quy tắc làm tròn và bằng chứng phiên bản tỷ giá.

Không dùng tỷ lệ giữa hai tổng trong fixture làm tỷ giá. Hai nhóm tiền không nhất thiết nói về cùng một tập nghiệp vụ.

## 7. Số lượng cần cả đơn vị và đối tượng đo

quantity=7, unit=KG chưa cho biết đang cân vật tư nào. Bảy kilogram M02 không thể được ghép với hai cái M03 rồi gọi là chín “đơn vị hàng”.

Trong fixture, miền material–unit cố định:

| material | unit hợp lệ | Ý nghĩa học tập |
|---|---|---|
| M01 | EA | Số đơn vị nguyên của vật tư M01 |
| M02 | KG | Số kilogram nguyên của vật tư M02 |
| M03 | EA | Số đơn vị nguyên của vật tư M03 |
| M04 | EA | Số đơn vị nguyên của vật tư M04 |

Miền này do bài đặt, không phải master material SAP. quantity là số nguyên có dấu, không mô phỏng chuyển đổi đơn vị hoặc số lượng thập phân.

### 7.1. Nhóm đối chiếu tối thiểu của số lượng

Bài nhóm quantity theo cặp [material, unit]. Hai vật tư cùng EA vẫn được giữ riêng vì báo cáo cần kiểm từng đối tượng đo. Nếu một yêu cầu khác chủ ý tổng “số cái” của nhiều vật tư, phải mô tả rõ tổng đó có ý nghĩa gì; không suy từ cùng tên unit.

Khi E3 sửa material từ M02 sang M04 và unit từ KG sang EA, toàn bộ bộ ba material–unit–quantity phải thay theo ảnh mới. Giữ material mới nhưng quantity/unit cũ tạo dữ liệu lai.

### 7.2. Không đưa material vào khóa chỉ để tránh cập nhật khó

Theo grain đang chọn, item vẫn là cùng K khi sửa phân loại material. Nếu thêm material vào K, dòng cũ M02 có thể còn nguyên và dòng mới M04 xuất hiện thêm. Đây không phải lịch sử được quản lý; chỉ là hai trạng thái bị để cùng tồn tại.

Nếu nghiệp vụ thật coi đổi material là hủy item cũ và tạo item mới, cần có quy tắc nguồn chứng minh điều đó. Không bắt hệ thống theo fixture khi yêu cầu thực tế khác.

## 8. Khóa đúng vẫn cần cách cập nhật đúng

Có hai luồng tổng hợp thường bị đánh đồng:

| Kiểu ảnh trong hợp đồng | Ý nghĩa amount=125000 | Cách hiểu trong mô hình trạng thái |
|---|---|---|
| Ảnh sau | Giá trị mới đầy đủ là 125000 | Thay ảnh cũ của cùng K |
| Số thay đổi cộng thêm | Thay đổi thêm 125000 | Cộng theo hợp đồng cộng thêm và chống phát lại phù hợp |

Giả sử ảnh trước là 120000, ảnh sau là 125000. Kết quả hiện tại đúng là 125000. Cộng hai ảnh thành 245000 là sai, dù khóa và currency đều đúng.

SAP yêu cầu xem loại ảnh delta cùng kiểu aDSO và hành vi cập nhật; ảnh sau và additive image không thể được diễn giải bằng một quy tắc tùy tiện. Đối với ghi đè, thứ tự các bản ghi cùng khóa cũng là điều cần bảo đảm. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Bài dùng **ảnh sau thay thế toàn bộ data fields** và DELETE riêng. Không mô phỏng các record mode SAP, không ánh xạ UPSERT/DELETE lab thành một mã SAP cụ thể.

### 8.1. Quy tắc ánh xạ nên có cả hành vi

Bảng ánh xạ không nên dừng ở source.amount→target.amount. Nó cần thể hiện:

- K được tạo từ đúng bảy trường và giữ nguyên biểu diễn.
- amountMinor và currency cùng thuộc một ảnh đã kiểm.
- quantity, unit và material cùng thuộc một ảnh.
- status có thể ghi đè nhưng không tạo danh tính mới.
- version tham gia hàng rào thứ tự, không tham gia K.
- thiếu data field không được hiểu là “giữ giá trị cũ” trong hợp đồng ảnh đầy đủ.

Trong SAP, transformation có thiết lập source/target, rule type, aggregation và currency/unit conversion tùy kịch bản. Cần ghi lại lựa chọn đó trong hồ sơ thiết kế thay vì suy từ tên trường. Bài chỉ thực hiện logic giả lập, không thay đổi transformation thật. [SAP Learning — Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf)

### 8.2. Thiếu trường trong ảnh sau không phải patch tự do

Oracle yêu cầu đầy đủ các data fields cho UPSERT. Nếu nguồn thật gửi partial update, hợp đồng và thuật toán phải khác. Không lấy một ảnh thiếu currency rồi tự kế thừa currency cũ chỉ vì điều đó làm chương trình chạy.

DELETE trong lab chỉ cần K và version. Nó không có amount=0 vì xóa dòng khác với giữ một dòng zero.

## 9. Fixture: tìm các trường khóa bằng phản ví dụ

Mọi dòng chưa ghi đè trong bảng dùng K mặc định:

- source=LAB_A, client=100, company=1000, year=2026;
- document=00008101, item=0010, ledger=0L;
- status=OPEN, version=1.

Ô “khác mặc định” chỉ ghi thành phần K thay đổi. Khi triển khai mã, mỗi dòng đều có đủ K; không có ô khóa trống hoặc kế thừa ngầm trong dữ liệu thực.

| ref | K khác mặc định | amountMinor | currency | quantity | material | unit |
|---|---|---:|---|---:|---|---|
| R1 | Không có | 120000 | VND | 2 | M01 | EA |
| R2 | item=0020 | -20000 | VND | -1 | M01 | EA |
| R3 | company=2000 | 70000 | VND | 7 | M02 | KG |
| R4 | year=2025 | 30000 | VND | 3 | M01 | EA |
| R5 | ledger=2L | 40000 | VND | 4 | M01 | EA |
| R6 | source=LAB_B | 50000 | VND | 5 | M01 | EA |
| R7 | client=200 | 60000 | VND | 6 | M01 | EA |
| R8 | document=00008102 | 2500 | USD | 1 | M03 | EA |
| R9 | document=00008103 | 0 | VND | 0 | M01 | EA |
| R10 | document=00008104 | 15000 | VND | 15 | M02 | KG |

Dữ liệu âm ở R2 được giữ nguyên theo hợp đồng có dấu. Không tự đổi thành trị tuyệt đối. Dòng R9 zero vẫn là một đối tượng hiện hữu.

### 9.1. Các phép thử bỏ từng thành phần

- Bỏ source: R1 va chạm R6.
- Bỏ client: R1 va chạm R7.
- Bỏ company: R1 va chạm R3.
- Bỏ year: R1 va chạm R4.
- Bỏ document: R1 va chạm R9.
- Bỏ item: R1 va chạm R2.
- Bỏ ledger: R1 va chạm R5.

Fixture chứng minh mỗi thành phần đều cần để phân biệt **chính mười dòng này**. Nó không chứng minh bảy thành phần đã đủ cho mọi dữ liệu tương lai. Muốn kết luận rộng hơn cần hợp đồng nguồn và kiểm chứng dữ liệu đại diện.

### 9.2. Số đối chiếu baseline

- Số dòng và số K phân biệt: 10.
- VND: 120000−20000+70000+30000+40000+50000+60000+0+15000 = 365000.
- USD: 2500 minor = 25,00 USD trong lab.
- M01/EA: 2−1+3+4+5+6+0 = 19.
- M02/KG: 7+15 = 22.
- M03/EA: 1.

Một tổng số lượng 42 không được dùng làm chỉ tiêu nghiệp vụ vì trộn cả vật tư và unit. Ngay cả 20 EA từ M01 và M03 cũng không thay thế hai nhóm chi tiết đã quy định.

## 10. Bốn sự kiện thay đổi và ảnh cuối độc lập

Các sự kiện đến theo thứ tự E1→E2→E3→E4. Không có thao tác hệ thật; đây chỉ là tên dữ liệu của bài.

| eventId | K đích | Nội dung mới hoặc thao tác | version |
|---|---|---|---:|
| E1 | K của R1 | amount=125000 VND; quantity=3 M01/EA; status=CLOSED | 2 |
| E2 | K của R8 | amount=3000 USD-minor; quantity=2 M03/EA; status=OPEN | 2 |
| E3 | K của R10 | amount=18000 VND; quantity=4 M04/EA; status=OPEN | 2 |
| E4 | K của R2 | DELETE; không có amount/currency/quantity | 2 |

Mỗi UPSERT trong mã chứa đầy đủ K và data fields. Bảng rút gọn để người học nhìn được phần thay đổi; nó không thay đổi yêu cầu full image.

### 10.1. Snapshot kỳ vọng được kê riêng

| ref nguồn | Tồn tại cuối | amountMinor | currency | quantity | material/unit | status | version |
|---|---|---:|---|---:|---|---|---:|
| R1 | Có | 125000 | VND | 3 | M01/EA | CLOSED | 2 |
| R2 | Không | Không áp dụng | Không áp dụng | Không áp dụng | Không áp dụng | Không áp dụng | 2 ở hàng rào version |
| R3 | Có | 70000 | VND | 7 | M02/KG | OPEN | 1 |
| R4 | Có | 30000 | VND | 3 | M01/EA | OPEN | 1 |
| R5 | Có | 40000 | VND | 4 | M01/EA | OPEN | 1 |
| R6 | Có | 50000 | VND | 5 | M01/EA | OPEN | 1 |
| R7 | Có | 60000 | VND | 6 | M01/EA | OPEN | 1 |
| R8 | Có | 3000 | USD | 2 | M03/EA | OPEN | 2 |
| R9 | Có | 0 | VND | 0 | M01/EA | OPEN | 1 |
| R10 | Có | 18000 | VND | 4 | M04/EA | OPEN | 2 |

Đối chiếu không được tạo expected bằng chính hàm apply đang được kiểm. Bài kê ảnh cuối riêng để một lỗi trong cập nhật không tự trở thành “đáp án đúng”.

### 10.2. Diễn giải số liệu cuối bằng tay

VND cuối = 365000 + 5000 + 3000 + 20000 = **393000**.

- E1 tăng 5000.
- E2 chỉ đổi USD.
- E3 tăng 3000.
- E4 bỏ dòng −20000 nên VND tăng 20000, không giảm.

USD cuối = **3000 minor**, tức 30,00 USD theo scale lab.

Có **9 dòng hiện hành**. E1, E2, E3 không thêm K; E4 bớt một K. Bốn sự kiện không có nghĩa thêm bốn dòng.

Số lượng cuối:

| material | unit | quantity | Lý do |
|---|---|---:|---|
| M01 | EA | 21 | Baseline19, E1 thêm1, E4 bỏ−1 |
| M02 | KG | 7 | Baseline22, E3 bỏ15 của R10 |
| M03 | EA | 2 | E2 thay1 thành2 |
| M04 | EA | 4 | E3 chuyển dòng R10 sang bộ ba mới |

Không giữ M02/KG=22 rồi thêm M04/EA=4. Đó sẽ là cộng hai ảnh của cùng K thay vì thay thế data fields.

## 11. Oracle JavaScript thuần bộ nhớ

### 11.1. Hợp đồng của oracle

- Chỉ chấp nhận các field đã kê; thừa hoặc thiếu field là lỗi.
- Khóa giữ chuỗi đúng độ dài và namespace lab.
- amountMinor/quantity là số nguyên an toàn; không ép kiểu.
- currency là primitive string trong miền; mảng hoặc String object bị từ chối.
- material–unit phải thuộc miền lab; status thuộc OPEN/CLOSED.
- Cùng eventId và cùng chữ ký chuẩn hóa trả DUPLICATE.
- Cùng eventId khác nội dung bị từ chối.
- version cũ hoặc bằng version hiện có bị từ chối nếu không phải replay.
- DELETE không rõ K hiện hữu bị từ chối trong hợp đồng này.
- Mọi kiểm tra hoàn tất trước khi đổi state; mỗi ca lỗi giữ nguyên fingerprint.
- Tập snapshot đầu vào có K trùng bị từ chối, kể cả hai payload giống nhau.
- Các tổng không được vượt miền số nguyên an toàn trong JavaScript.

Đây là mô hình học tập của trạng thái theo K, không phải bộ máy activation của aDSO. Mã không có file I/O, mạng, SAP SDK hoặc truy vấn hệ thống.

```javascript
"use strict";
// Fixture tổng hợp; không có I/O hoặc thư viện SAP.
const KF = ["source","client","company","year","document","item","ledger"];
const DF = ["amountMinor","currency","quantity","unit","material","status","version"];
const fields = [...KF,...DF];
const patterns = [/^LAB_[AB]$/, /^\d{3}$/, /^\d{4}$/, /^\d{4}$/,
                  /^\d{8}$/, /^\d{4}$/, /^(0L|2L)$/];
const unitOf = Object.freeze({M01:"EA",M02:"KG",M03:"EA",M04:"EA"});
let checks = 0;
const assert = (ok,label) => { checks++; if (!ok) throw Error("ASSERT:"+label); };
const fail = c => { throw Error(c); };
const plain = x => x !== null && typeof x === "object" &&
  !Array.isArray(x) && Object.getPrototypeOf(x) === Object.prototype;
const shape = (x,ks) => plain(x) &&
  Object.keys(x).sort().join("|") === [...ks].sort().join("|");
function keyParts(a) {
  if (!Array.isArray(a) || a.length !== KF.length ||
      a.some((v,i) => typeof v !== "string" || !patterns[i].test(v)))
    fail("KEY");
  return [...a];
}
const key = r => JSON.stringify(keyParts(KF.map(k=>r[k])));
function valid(r) {
  if (!shape(r,fields)) fail("ROW_SHAPE");
  key(r);
  if (typeof r.currency !== "string" || !["VND","USD"].includes(r.currency))
    fail("CURRENCY");
  if (!Number.isSafeInteger(r.amountMinor)) fail("AMOUNT");
  if (!Number.isSafeInteger(r.quantity)) fail("QUANTITY");
  if (typeof r.material !== "string" ||
      !Object.hasOwn(unitOf,r.material)) fail("MATERIAL");
  if (typeof r.unit !== "string" || r.unit !== unitOf[r.material])
    fail("UNIT_MATERIAL");
  if (typeof r.status !== "string" || !["OPEN","CLOSED"].includes(r.status))
    fail("STATUS");
  if (!Number.isSafeInteger(r.version) || r.version < 1) fail("VERSION");
  return {...r};
}
const copy = x => structuredClone(x);
const baseRow = {
  source:"LAB_A",client:"100",company:"1000",year:"2026",
  document:"00008101",item:"0010",ledger:"0L",amountMinor:120000,
  currency:"VND",quantity:2,unit:"EA",material:"M01",status:"OPEN",version:1
};
const make = changes => ({...baseRow,...changes});
const baseline = [
  make({}),
  make({item:"0020",amountMinor:-20000,quantity:-1}),
  make({company:"2000",amountMinor:70000,quantity:7,material:"M02",unit:"KG"}),
  make({year:"2025",amountMinor:30000,quantity:3}),
  make({ledger:"2L",amountMinor:40000,quantity:4}),
  make({source:"LAB_B",amountMinor:50000,quantity:5}),
  make({client:"200",amountMinor:60000,quantity:6}),
  make({document:"00008102",amountMinor:2500,currency:"USD",quantity:1,material:"M03"}),
  make({document:"00008103",amountMinor:0,quantity:0}),
  make({document:"00008104",amountMinor:15000,quantity:15,material:"M02",unit:"KG"})
];
function totals(rows) {
  const money = {}, quantity = {};
  const add = (o,k,v) => {
    const n=(o[k]??0)+v;
    if (!Number.isSafeInteger(n)) fail("TOTAL_RANGE");
    o[k]=n;
  };
  for (const r of rows) {
    add(money,r.currency,r.amountMinor);
    add(quantity,JSON.stringify([r.material,r.unit]),r.quantity);
  }
  return {count:rows.length,money,quantity};
}
const signature = rows => JSON.stringify(
  rows.map(r=>[key(r),...DF.map(f=>r[f])]).sort((a,b)=>a[0].localeCompare(b[0]))
);
function difference(actual,expected) {
  const map = rows => {
    const m=new Map();
    for (const r of rows) {
      valid(r); const k=key(r);
      if(m.has(k)) fail("DUPLICATE_KEY");
      m.set(k,r);
    }
    return m;
  };
  const a=map(actual), e=map(expected);
  return {
    missing:[...e.keys()].filter(k=>!a.has(k)).sort(),
    extra:[...a.keys()].filter(k=>!e.has(k)).sort(),
    changed:[...e.keys()].filter(k=>a.has(k) &&
      DF.some(f=>a.get(k)[f]!==e.get(k)[f])).sort()
  };
}
function engine(input) {
  const rows=new Map(), versions=new Map(), seen=new Map();
  for(const raw of input) {
    const r=valid(raw), k=key(r);
    if(rows.has(k)) fail("DUPLICATE_KEY");
    rows.set(k,r); versions.set(k,r.version);
  }
  totals([...rows.values()]);
  const snapshot=()=>[...rows.values()].map(copy);
  const fingerprint=()=>JSON.stringify({
    rows:signature(snapshot()),
    versions:[...versions].sort(),
    seen:[...seen].sort()
  });
  function apply(e) {
    if(!plain(e) || typeof e.eventId!=="string" ||
       !/^E\d+$/.test(e.eventId)) fail("EVENT");
    let k,v,r,parts;
    if(e.kind==="UPSERT") {
      if(!shape(e,["eventId","kind","row"])) fail("EVENT_SHAPE");
      r=valid(e.row); parts=KF.map(f=>r[f]); k=key(r); v=r.version;
    } else if(e.kind==="DELETE") {
      if(!shape(e,["eventId","kind","key","version"])) fail("EVENT_SHAPE");
      parts=keyParts(e.key); k=JSON.stringify(parts); v=e.version;
      if(!Number.isSafeInteger(v)||v<1) fail("VERSION");
    } else fail("KIND");
    const sig=JSON.stringify([e.kind,parts,v,r?DF.map(f=>r[f]):null]);
    if(seen.has(e.eventId)) {
      if(seen.get(e.eventId)!==sig) fail("EVENT_ID_CONFLICT");
      return "DUPLICATE";
    }
    const old=versions.get(k);
    if(old!==undefined && v<old) fail("STALE_VERSION");
    if(old!==undefined && v===old) fail("VERSION_CONFLICT");
    if(e.kind==="DELETE" && !rows.has(k)) fail("UNKNOWN_DELETE");
    const candidate=new Map(rows);
    if(r) candidate.set(k,r); else candidate.delete(k);
    totals([...candidate.values()]); // không đổi state nếu vượt miền tổng an toàn
    if(r) rows.set(k,r); else rows.delete(k);
    versions.set(k,v); seen.set(e.eventId,sig);
    return "APPLIED";
  }
  return {snapshot,fingerprint,apply};
}
const events = [
  {eventId:"E1",kind:"UPSERT",row:make({amountMinor:125000,quantity:3,status:"CLOSED",version:2})},
  {eventId:"E2",kind:"UPSERT",row:make({document:"00008102",amountMinor:3000,currency:"USD",quantity:2,material:"M03",version:2})},
  {eventId:"E3",kind:"UPSERT",row:make({document:"00008104",amountMinor:18000,quantity:4,material:"M04",unit:"EA",version:2})},
  {eventId:"E4",kind:"DELETE",key:KF.map(f=>baseline[1][f]),version:2}
];
// Expected được kê riêng, không dựng bằng cách gọi lại apply.
const expected = [
  make({amountMinor:125000,quantity:3,status:"CLOSED",version:2}),
  make({company:"2000",amountMinor:70000,quantity:7,material:"M02",unit:"KG"}),
  make({year:"2025",amountMinor:30000,quantity:3}),
  make({ledger:"2L",amountMinor:40000,quantity:4}),
  make({source:"LAB_B",amountMinor:50000,quantity:5}),
  make({client:"200",amountMinor:60000,quantity:6}),
  make({document:"00008102",amountMinor:3000,currency:"USD",quantity:2,material:"M03",version:2}),
  make({document:"00008103",amountMinor:0,quantity:0}),
  make({document:"00008104",amountMinor:18000,quantity:4,material:"M04",unit:"EA",version:2})
];
assert(baseline.length===10,"baseline-count");
assert(new Set(baseline.map(key)).size===10,"baseline-keys");
assert(totals(baseline).money.VND===365000,"baseline-vnd");
assert(totals(baseline).money.USD===2500,"baseline-usd");
for(const omitted of KF) {
  const projected=baseline.map(r=>JSON.stringify(KF.filter(f=>f!==omitted).map(f=>r[f])));
  assert(new Set(projected).size<10,"collision-without-"+omitted);
}
const store=engine(baseline), before=JSON.stringify(baseline);
for(const e of events) assert(store.apply(e)==="APPLIED","apply-"+e.eventId);
assert(JSON.stringify(baseline)===before,"input-unmodified");
const final=store.snapshot(), t=totals(final), q=t.quantity;
assert(t.count===9 && t.money.VND===393000 && t.money.USD===3000,"final-money");
assert(q['["M01","EA"]']===21 && q['["M02","KG"]']===7 &&
       q['["M03","EA"]']===2 && q['["M04","EA"]']===4,"final-quantity");
assert(signature(final)===signature(expected),"exact-snapshot");
assert(Object.values(difference(final,expected)).every(a=>a.length===0),"exact-diff");
const stable=store.fingerprint();
for(const e of events) assert(store.apply(copy(e))==="DUPLICATE","replay-"+e.eventId);
assert(store.fingerprint()===stable,"replay-unchanged");
let rejected=0;
function rejects(event,code) {
  const fp=store.fingerprint(); let got="";
  try{store.apply(event);}catch(e){got=e.message;}
  assert(got===code,"reject-"+code);
  assert(store.fingerprint()===fp,"unchanged-"+code);
  rejected++;
}
const up=(id,changes)=>({eventId:id,kind:"UPSERT",row:make({version:3,...changes})});
rejects(up("E11",{item:10}),"KEY");
rejects(up("E12",{document:"8101"}),"KEY");
rejects(up("E13",{currency:["VND"]}),"CURRENCY");
rejects(up("E14",{currency:new String("VND")}),"CURRENCY");
rejects(up("E15",{amountMinor:"125000"}),"AMOUNT");
rejects(up("E16",{amountMinor:Number.MAX_SAFE_INTEGER+1}),"AMOUNT");
rejects(up("E17",{quantity:0.5}),"QUANTITY");
rejects(up("E18",{material:"M02",unit:"EA"}),"UNIT_MATERIAL");
rejects(up("E19",{status:""}),"STATUS");
rejects(up("E20",{version:1}),"STALE_VERSION");
rejects(up("E21",{version:2}),"VERSION_CONFLICT");
rejects({...copy(events[0]),row:make({amountMinor:1,version:2})},"EVENT_ID_CONFLICT");
rejects({eventId:"E22",kind:"DELETE",key:events[3].key.slice(0,6),version:3},"KEY");
rejects({eventId:"E23",kind:"ADD",row:make({})},"KIND");
const missingCurrency=up("E24",{}); delete missingCurrency.row.currency;
rejects(missingCurrency,"ROW_SHAPE");
const extraField=up("E25",{}); extraField.row.request="REQ_X";
rejects(extraField,"ROW_SHAPE");
let duplicateError="";
try{engine([...baseline,copy(baseline[0])]);}catch(e){duplicateError=e.message;}
assert(duplicateError==="DUPLICATE_KEY","duplicate-baseline");
const bad=copy(expected);
bad[0].amountMinor-=1000; bad[1].amountMinor+=1000;
assert(totals(bad).money.VND===t.money.VND,"offset-same-total");
assert(difference(bad,expected).changed.length===2,"offset-detected");
const zeroMissing=expected.filter(r=>r.document!=="00008103");
assert(totals(zeroMissing).money.VND===t.money.VND,"zero-same-total");
assert(difference(zeroMissing,expected).missing.length===1,"zero-detected");
const replaced=copy(expected); replaced[7].document="00009999";
assert(totals(replaced).count===t.count &&
       totals(replaced).money.VND===t.money.VND,"replacement-same-controls");
const d=difference(replaced,expected);
assert(d.missing.length===1 && d.extra.length===1 && d.changed.length===0,"replacement-detected");
const wrongQuantity=copy(expected); wrongQuantity[0].quantity++;
assert(difference(wrongQuantity,expected).changed.length===1,"quantity-detected");
assert(store.fingerprint()===stable,"negative-suite-state-unchanged");
console.log(JSON.stringify({result:"PASS",checks,rejected,applied:events.length,
  replay:events.length,baseline:totals(baseline),final:t},null,2));
```

### 11.2. Kết quả dự kiến

Oracle in ra result=PASS, 66 phép assert, 16 sự kiện bị từ chối có kiểm state không đổi, 4 APPLIED và 4 DUPLICATE ở vòng replay. Các kiểm tra snapshot trùng và sai lệch đối chiếu nằm trong 66 assert nhưng không được cộng thành sự kiện vận chuyển.

| Nhóm kết quả | Số liệu |
|---|---|
| Baseline | 10 dòng; VND365000; USD2500 minor |
| Baseline quantity | M01/EA19; M02/KG22; M03/EA1 |
| Sau bốn sự kiện | 9 dòng; VND393000; USD3000 minor |
| Final quantity | M01/EA21; M02/KG7; M03/EA2; M04/EA4 |
| Replay bốn sự kiện | 4 DUPLICATE; fingerprint không đổi |
| Snapshot cuối đúng | missing=0; extra=0; changed=0 |
| Hai lỗi tiền bù trừ | Tổng không đổi; changed=2 |
| Bỏ dòng zero R9 | Tổng VND không đổi; missing=1 |
| Thay K của dòng zero | Count/tổng không đổi; missing=1, extra=1 |
| Sửa quantity một dòng | changed=1 dù tiền không đổi |

### 11.3. Mỗi loại kiểm tra bảo vệ điều gì?

**Kiểm shape** ngăn một ảnh thiếu hoặc thừa trường bị chấp nhận ngoài hợp đồng. Ví dụ, request không thuộc data fields. Bài từ chối trường thừa thay vì lặng lẽ biến nó thành một phần trạng thái.

**Kiểm kiểu và miền** ngăn coercion. Mảng ["VND"] có thể biến thành chuỗi "VND" ở một số phép toán JavaScript; oracle không cho phép hành vi đó thay kiểm tra kiểu.

**Kiểm khóa** ngăn mất namespace, số không đầu hoặc item. Nhưng nó không chứng minh mã nguồn có đúng thực thể nghiệp vụ nếu raw data đã sai.

**Kiểm version và eventId** phân biệt sửa đổi mới, replay và xung đột. Phiên bản chỉ có ý nghĩa vì hợp đồng lab đã quy định.

**Đối chiếu toàn dòng** kiểm K cùng mọi data/control field. Một tổng đúng không thể thay nó.

### 11.4. Vì sao phải kiểm fingerprint sau lỗi?

Một hàm có thể ném exception sau khi đã đổi một phần state. Nếu chỉ kiểm rằng “có lỗi”, ta bỏ qua việc rows đã bị đổi nhưng versions chưa đổi, hoặc seen đã nhận event dù dòng chưa áp dụng.

Bài chụp fingerprint gồm rows, versions và seen trước mỗi ca lỗi; sau lỗi phải bằng nhau. Mục tiêu là chứng minh tính bất biến của các ca âm đã nêu trong hàm bộ nhớ.

Không suy ra từ đó rằng SAP thật có cùng ranh giới transaction, thông báo lỗi hay cơ chế khôi phục. Muốn xác nhận runtime thật cần một kế hoạch kiểm thử riêng, đúng quyền và kịch bản.

### 11.5. Những điều oracle cố ý chưa chứng minh

- Không chứng minh source provider có phát đủ dữ liệu.
- Không kiểm metadata InfoObject, compounding hoặc quan hệ tham chiếu BW.
- Không mô phỏng SID, conversion routine, activation, change log hay DTP.
- Không xác nhận source version có thật hoặc thứ tự có được bảo đảm trong SAP.
- Không có lưu bền, crash recovery, nhiều tiến trình hoặc giao dịch phân tán.
- Không có phân quyền, tenant isolation, retention hoặc performance thực tế.
- Không chứng minh mọi kiểu object JavaScript bất thường đều đã được khảo sát.
- Không mô phỏng currency conversion, đơn vị thay thế hay decimal behavior thật.
- Không xử lý partial update, đổi K hoặc gộp/tách item.
- Không tự xác định tính duy nhất trong dữ liệu ngoài fixture.

Các giới hạn này phải đi cùng kết quả PASS, không bị bỏ khỏi biên bản bàn giao.

## 12. Hồ sơ thiết kế cần cho phép người khác kiểm lại

Sau khi hiểu fixture, hãy biểu diễn lựa chọn aDSO thành một hồ sơ thiết kế ngắn, không phải một ảnh chụp giao diện.

### 12.1. Phần nhận diện và phạm vi

- Tên logic của tập dữ liệu.
- Sản phẩm và release nguồn/đích cần xác minh.
- Provider/object và phạm vi nguồn.
- Mục đích: trạng thái hiện tại, lịch sử hay snapshot.
- Grain bằng câu, không dùng tên bảng thay mô tả nghiệp vụ.
- Vai trò trong luồng: giữ raw, harmonize hay phục vụ phân tích.
- Các phần chưa có bằng chứng phải ghi CHƯA XÁC MINH.

Ở bài này, danh tính nguồn/đích thật chưa được cung cấp. Không tự điền tên DataSource hoặc mã aDSO giống một đối tượng đã tồn tại.

### 12.2. Phần khóa và trường

Hồ sơ cần có K theo thứ tự, kiểu, độ dài, namespace và bằng chứng tính duy nhất; danh sách data fields với ngữ nghĩa; các nhóm cập nhật nguyên vẹn amount–currency và quantity–unit–material; chính sách null/default và biểu diễn raw/canonical.

Đối với version, phải ghi rõ phạm vi so sánh và trường hợp không có bằng chứng thứ tự. Đối với status, phải ghi nó là thuộc tính thay đổi của cùng K hay một thành phần grain khác. Không để quyết định này ẩn trong transformation.

### 12.3. Phần hành vi và đối chiếu

Cần nêu loại ảnh nguồn, hành vi của từng trường, quy tắc replay/xung đột, cách xóa và bằng chứng đối chiếu theo cùng scope/cut. Tổng tiền tách currency, quantity tách đối tượng/đơn vị và toàn dòng phải được kiểm riêng.

Một kết luận mẫu cho bài:

> Với dữ liệu tổng hợp và hợp đồng full after-image đã kê, bảy thành phần K phân biệt đủ mười dòng baseline. Sau bốn sự kiện, snapshot có chín K, VND393000 và USD3000 minor; từng data field khớp ảnh kỳ vọng. Replay không đổi trạng thái, các ca âm đã nêu bị từ chối. Kết quả này không xác nhận thiết kế hoặc runtime SAP thật.

### 12.4. Quyết định không thể suy từ fixture

Fixture không quyết định model type, transport, tối ưu phân vùng hay retention. Nó cũng không cấp quyền tạo/sửa đối tượng. Nếu dữ liệu thật cho thấy thiếu một thành phần K, đó là phát hiện cần quy trình thay đổi thiết kế, không phải lý do tự sửa hệ thống đang chạy.

Thay khóa của một đối tượng có dữ liệu là thay đổi có hệ quả về lịch sử, downstream và đối chiếu. Không mô tả như chỉnh một nhãn cột. Bài không đưa lệnh remodeling hay thao tác triển khai.

## 13. Sản phẩm mẫu: hồ sơ khóa và trường K7-v1

### 13.1. Bối cảnh và đầu vào có phiên bản

Nhóm phân tích tổng hợp LAB muốn giữ một trạng thái hiện hành cho mỗi item, nhưng vẫn chứng minh được việc sửa trạng thái, đổi phân loại vật tư và xóa dòng âm. Gói đầu vào của **K7-v1** gồm đúng mười dòng baseline ở mục 9, bốn sự kiện E1→E4 ở mục 10 và snapshot kỳ vọng độc lập ở mục 10.1. Đây là phạm vi nhiều source/client/company/year/ledger có chủ ý; không được lọc bớt các dòng gây va chạm để làm khóa ngắn trông hợp lệ.

Người nhận hồ sơ cần trả lời hai câu hỏi riêng: thiết kế logic có giữ đúng fixture không, và có đủ bằng chứng triển khai sang SAP thật không? Câu đầu được kiểm trong bài. Câu sau chưa có metadata/provider/release hoặc quyền vận hành nên phải để CHƯA XÁC MINH.

### 13.2. Hồ sơ bàn giao hoàn chỉnh

| Thành phần K7-v1 | Quyết định và bằng chứng bàn giao |
|---|---|
| Mục đích | Trạng thái hiện hành của item chứng từ, không phải bảng lịch sử hoặc nhật ký nhận |
| Grain | Một trạng thái mới nhất đã chấp nhận của item trong source/client/company/year/ledger xác định |
| K theo thứ tự | source, client, company, year, document, item, ledger; không thêm amount, status, material, version hoặc request |
| Biểu diễn K | Primitive string và miền/độ dài mục 4.1; document 00008101, item 0010 giữ số không đầu; không tự đệm hoặc cắt |
| Tiền | amountMinor có dấu cùng currency; VND nguyên đồng và USD cent trong lab; không quy đổi hoặc cộng chéo currency |
| Lượng | quantity có dấu cùng material và unit; nhóm đối chiếu theo material/unit, không gom mọi EA |
| Thuộc tính thay đổi | status và material là data fields theo grain này; thay đổi không được tự sinh K mới |
| Hành vi ảnh | UPSERT là ảnh đầy đủ thay toàn bộ data fields; DELETE có K/version, không thay bằng amount zero |
| Thứ tự và replay | version tăng theo K; eventId cùng payload là DUPLICATE, khác payload là xung đột; lỗi không đổi rows/versions/seen |
| Fields hay InfoObjects | Mô hình logic lab dùng trường tường minh; lựa chọn vật lý/InfoObject và tham chiếu BW chưa được chốt nếu thiếu metadata và yêu cầu master/text/hierarchy |
| Baseline | 10 K; VND365000; USD2500 minor; M01/EA19, M02/KG22, M03/EA1 |
| Trạng thái sau E4 | 9 K theo đầy đủ các dòng ở mục 10.1; R2 vắng nhưng version cuối còn được nhớ; R9 zero vẫn có mặt |
| Tiền và lượng cuối | VND393000; USD3000 minor; M01/EA21, M02/KG7, M03/EA2, M04/EA4 |
| Đối chiếu | missing=0, extra=0, changed=0 trên K và mọi data/control field so với snapshot độc lập; không thay bằng kiểm tổng |
| Phản chứng | Bỏ từng thành phần K gây collision; offset cho changed=2; mất R9 cho missing=1; thay K zero cho missing=1/extra=1 |
| Kết quả logic | 66 assert PASS; bốn APPLIED, bốn DUPLICATE, 16 sự kiện âm bị từ chối và không đổi fingerprint |
| Phần chưa xác nhận | Metadata nguồn/đích, model type, tham chiếu/scale thực, thứ tự provider, activation, quyền, lưu bền, hiệu năng và runtime SAP |
| Quyết định bàn giao | PASS_LOGIC_FIXTURE đối với K7-v1; HOLD_IMPLEMENTATION cho SAP thật, không phải phê duyệt tạo hoặc sửa đối tượng |

Hồ sơ này cộng với từ điển trường, bảng baseline, bốn sự kiện, snapshot độc lập và oracle trong bài là sản phẩm có thể kiểm lại. Mã K7-v1 là tên gói thiết kế tổng hợp, không phải tên aDSO đã được tạo trong một hệ SAP.

### 13.3. Vì sao chọn các quyết định này?

1. **Giữ namespace trong K để phân biệt nghiệp vụ độc lập.** R1/R3 cùng document/item nhưng khác company; R1/R6 khác source. Mười dòng không được gộp chỉ vì cùng hai mã hiển thị. Bằng chứng collision kiểm chính các thành phần được đề xuất, thay vì dựa vào cảm giác khóa đủ dài.
2. **Giữ trường biến động ngoài K để phản ánh cùng danh tính.** E1 đổi amount/status và E3 đổi material/unit/quantity, nhưng mỗi sự kiện vẫn sửa một K đang có. Lịch sử, nếu cần, phải là grain riêng với chính sách chọn current; không vô tình biến sửa đổi thành insert.
3. **Thay đồng bộ các nhóm data fields để tránh dữ liệu lai.** E3 phải bỏ đóng góp M02/KG15 của R10 rồi thể hiện M04/EA4. Giữ material mới cùng quantity/unit cũ có thể không làm lệch tiền nhưng sai nghĩa số lượng.
4. **So toàn dòng trước khi tin tổng để phát hiện sai bù trừ và zero.** Hai amount sai đối nhau có cùng tổng VND; thay K dòng zero còn giữ cả count. Vì vậy, bằng chứng đạt phải có tập K, multiplicity và payload, rồi mới đến tổng đúng nhóm.
5. **Giữ kết quả lab tách khỏi lựa chọn vật lý để không hứa quá bằng chứng.** Oracle không biết InfoObject thực, conversion routine hay giới hạn trường đích. Hồ sơ ghi HOLD phần đó, không dùng việc JavaScript nhận một giá trị để chứng nhận aDSO thật lưu đúng.

### 13.4. Ngoại lệ và tiêu chí nghiệm thu

Nếu yêu cầu bổ sung “một item có hai vai trò tiền trên hai dòng”, phải dừng chứng nhận K7-v1 cho phạm vi mới: grain và thành phần phân biệt vai trò tiền chưa có. Không tự thêm currency vào K hoặc gộp hai dòng. Nếu provider chỉ gửi partial image, cũng không kế thừa quy tắc full-image; cần hợp đồng mới chỉ rõ trường vắng nghĩa gì. Nếu mã nguồn dài hơn miền đích, giữ vấn đề CHƯA ÁNH XẠ và trình bằng chứng raw/canonical theo quyền phù hợp, không cắt chuỗi cho vừa.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Mười dòng baseline K7-v1 | So tính duy nhất theo K7 và lần lượt bỏ từng thành phần | K7 có 10 khóa; mỗi phép bỏ đều lộ collision; không loại dòng để làm PASS |
| AC2 | Baseline và E1→E4 hợp lệ | Áp full after-image và DELETE theo hợp đồng lab | Snapshot còn 9 K; R2 vắng, R9 zero có mặt; mọi field khớp mục 10.1 |
| AC3 | Snapshot sau E4 | Đối chiếu tiền và lượng độc lập | VND393000/USD3000 minor; M01/EA21, M02/KG7, M03/EA2, M04/EA4; không có tổng chéo nhóm |
| AC4 | State sau E4 và bản sao bốn event gốc | Nhận lại đúng eventId/payload | Bốn DUPLICATE và fingerprint rows/versions/seen không đổi |
| AC5 | Các biến thể offset, bỏ zero hoặc thay K của zero được thử riêng | So với expected độc lập | Lần lượt changed=2; missing=1; missing=1/extra=1, dù tổng tiền không đổi |
| AC6 | Yêu cầu vai trò tiền mới, partial image hoặc metadata thực chưa có | Đề nghị áp kết quả lab sang SAP | HOLD phần chưa chứng minh, ghi bằng chứng cần bổ sung; không triển khai hay hợp thức hóa K7-v1 ngoài phạm vi |

## Lỗi thường gặp và cách sửa

### Lỗi 1. Chỉ dùng document và item

Trong fixture, nhiều dòng có cùng document/item nhưng khác company, year, ledger, source hoặc client. Bỏ namespace có thể ghi đè hoặc gộp các nghiệp vụ độc lập.

Cách kiểm: chiếu bộ dữ liệu theo khóa đề xuất, giữ đầy đủ nhóm va chạm và giải thích từng trường hợp. Không chỉ báo “có trùng” rồi loại bớt dòng.

### Lỗi 2. Thêm amount vào khóa

Khi R1 đổi120000→125000, khóa mới khác khóa cũ. Nếu chỉ insert, cả hai dòng có thể còn cùng tồn tại. Đó không còn là trạng thái hiện tại.

Cách sửa thiết kế: giữ amount làm dữ liệu phụ thuộc K; nếu cần lịch sử, định nghĩa grain lịch sử riêng cùng cách chọn hiện hành.

### Lỗi 3. Thêm status hoặc material để khỏi bị ghi đè

OPEN→CLOSED và M02→M04 trở thành nhiều khóa. Tổng tăng không giải thích được bằng nghiệp vụ mới vì thực chất chỉ có sửa đổi.

Cách kiểm: dùng sự kiện E1/E3 và yêu cầu số K không tăng. Không dùng “số dòng nguồn đến” làm số dòng hiện hành kỳ vọng.

### Lỗi 4. Ép mã sang số hoặc cắt chuỗi theo độ dài đích

Chuyển 00008101 thành8101 hoặc cắt mã dài có thể tạo join miss/collision. Việc hệ đích nhận được chuỗi không chứng minh ánh xạ đúng.

Cách xử lý trên hồ sơ: nêu raw, canonical, quy tắc chuyển đổi và ca không biểu diễn được; không âm thầm cắt.

### Lỗi 5. Bỏ currency hoặc unit vì chỉ có một loại trong mẫu đầu

Một tập mẫu chưa có USD không bảo đảm toàn bộ miền chỉ VND. Cột unit bị mặc định cũng có thể giữ lại một con số đúng nhưng gán sai nghĩa.

Cách kiểm: có ít nhất hai currency, hai unit và hai material cùng unit để kiểm mức nhóm đối chiếu.

### Lỗi 6. Bỏ các dòng zero hoặc đổi dấu dữ liệu âm

R9 zero vẫn mang danh tính. Xóa nó không đổi tổng nhưng làm thiếu một K. Bỏ R2 âm hoặc đổi thành dương làm sai cả baseline và kết quả delete.

Cách kiểm: so tập K và giữ các dòng zero/âm theo hợp đồng. Không dùng “làm sạch” để đổi nghĩa nghiệp vụ.

### Lỗi 7. Xem sum khớp là đủ

Giảm R1 đi1000 và tăng R3 thêm1000 giữ nguyên tổng VND. Một báo cáo tổng có thể không lộ lỗi, nhưng đối chiếu chứng từ phải chỉ ra hai dòng sai.

Cách kiểm: đối chiếu missing/extra/changed theo K và toàn bộ trường, không chỉ tổng/counter.

### Lỗi 8. Gộp mọi EA thành một nhóm mặc định

M01, M03 và M04 đều EA nhưng là ba đối tượng đo khác nhau. Tổng EA có thể hữu ích cho một câu hỏi được định nghĩa rõ; nó không thay tiêu chí đối chiếu theo material/unit.

Cách kiểm: giữ tổng từng material/unit và thay material mà không thay tiền để bảo đảm lỗi vẫn được phát hiện.

### Lỗi 9. Dùng khóa kỹ thuật làm khóa hiện hành

Mỗi lần nhận lại có request/record khác nên không còn ghi đè. Bảng tích lũy các lần vận chuyển thay vì một trạng thái cho mỗi item.

Cách kiểm: phát lại cùng bốn sự kiện, đòi fingerprint không đổi. Nhật ký nhận có thể tăng ở hệ khác, nhưng trạng thái nghiệp vụ không được tăng theo số lần nhận.

## Bài thực hành

### Bài 1. Chọn grain và phản bác khóa ngắn

Đầu vào: mười dòng baseline và bảy thành phần K. Hãy chọn một câu grain cho mô hình hiện tại; sau đó đề xuất khóa chỉ gồm document/item và chỉ ra ít nhất bốn cặp bị gộp sai.

Đầu ra: câu grain, khóa đề xuất đúng và bảng cặp va chạm. Giải thích tại sao kiểm mười dòng chưa đủ để chứng nhận tính duy nhất của mọi dữ liệu tương lai.

### Bài 2. Phân loại trường

Đầu vào: source, company, document, item, amountMinor, currency, quantity, material, unit, status, version, eventId và request giả định.

Đầu ra: bảng phân loại K/data/control/transport, nêu trường nào nằm ngoài bản ghi snapshot của oracle. Giải thích vì sao một characteristic không nhất thiết thuộc khóa.

### Bài 3. Tính các mốc tiền và số dòng

Đầu vào: baseline và sự kiện E1→E4. Tính count, VND và USD-minor sau từng sự kiện. Không nhìn snapshot kỳ vọng trước khi tính.

Đầu ra: bốn mốc có giải thích dấu của E4; một kết luận vì sao không có “tổng mọi currency”.

### Bài 4. Tính nhóm quantity

Đầu vào: bảng baseline và E1/E2/E3/E4. Tính từng nhóm material/unit trước và sau. Một người giữ M02/KG=22 rồi cộng M04/EA=4: chỉ ra họ đã hiểu sai điều gì.

Đầu ra: hai bảng nhóm và một giải thích gắn với K của R10, không chỉ nói “không cộng khác đơn vị”.

### Bài 5. Tổng đúng nhưng chứng từ sai

Đầu vào: snapshot kỳ vọng. Giảm amount của R1 đi1000, tăng amount của R3 thêm1000. Ở biến thể độc lập khác, bỏ R9. Không cộng hai biến thể thành một case.

Đầu ra: count/tổng cho từng case, các loại diff và quyết định đạt/không đạt. Giải thích vì sao hai lỗi cần hai lý do khác nhau.

### Bài 6. Dự đoán lỗi trước khi chạy oracle

Đầu vào: các thay đổi độc lập currency=["VND"]; item=10; material=M02 nhưng unit=EA; E1 nhận lại với amount khác; version1 cho R1 sau E1; DELETE thiếu ledger.

Đầu ra: mã lỗi mong đợi và lý do fingerprint phải giữ nguyên. Không sửa mã để chấp nhận dữ liệu chỉ vì nhìn giống hợp lệ.

### Bài 7. Mô hình hiện tại và lịch sử

Đầu vào: yêu cầu mới “phải xem được từng phiên bản và vẫn có báo cáo hiện hành”. Không được chỉ thêm version vào khóa rồi dừng.

Đầu ra: hai mô tả grain, cách liên hệ hai tập dữ liệu ở mức thiết kế và tiêu chí chọn hiện hành. Ghi rõ phần nào chưa được fixture kiểm, không đưa lệnh tạo/sửa đối tượng.

### Bài 8. Viết biên bản kiểm tra

Đầu vào: kết quả oracle PASS và các giới hạn trong mục 11.5. Viết tối đa 12 dòng gồm K, ảnh cập nhật, nhóm tham chiếu, số liệu baseline/final, replay/ca âm, đối chiếu toàn dòng và điều SAP thật chưa xác minh.

Đầu ra: biên bản đủ để người khác kiểm lại fixture, không chứa khẳng định đã nạp, đã activation, đã kiểm quyền hoặc đã benchmark SAP.

<details>
<summary>Gợi ý tự đối chiếu tám bài</summary>

**Bài 1.** Grain đúng là trạng thái hiện hành của item trong source/client/company/year/document/item/ledger xác định. Chỉ document/item sẽ gộp R1 với R3, R4, R5, R6, R7; nhiều hơn bốn cặp. Fixture phản bác khóa ngắn bằng dữ liệu cụ thể, nhưng tính đủ của khóa cho dữ liệu thật vẫn cần hợp đồng provider.

**Bài 2.** source/company/document/item là một phần K, nhưng K còn client/year/ledger. amountMinor/currency/quantity/material/unit/status là data; version là kiểm soát thứ tự được giữ trong snapshot lab; eventId thuộc bao sự kiện và không phải field snapshot; request giả định là tọa độ vận chuyển không mô phỏng. Characteristic như status có thể là dữ liệu phụ thuộc K, không phải mọi đặc tính đều định danh dòng.

**Bài 3.** Sau E1: 10 dòng, VND370000, USD2500. Sau E2: 10, VND370000, USD3000. Sau E3: 10, VND373000, USD3000. Sau E4: 9, VND393000, USD3000. Xóa số âm−20000 làm tổng tăng20000. Hai currency có thang khác nhau và không có tỷ giá/hợp đồng quy đổi nên không tạo tổng chung.

**Bài 4.** Trước: M01/EA19, M02/KG22, M03/EA1. Sau: M01/EA21, M02/KG7, M03/EA2, M04/EA4. R10 vẫn cùng K; E3 thay toàn bộ bộ ba material/unit/quantity nên phải loại đóng góp15KG cũ rồi thể hiện4EA mới. Không phải nghiệp vụ phát sinh một dòng thứ hai.

**Bài 5.** Ca bù trừ vẫn9 dòng, VND393000, USD3000; changed=2 nên FAIL. Ca bỏ R9 còn8 dòng nhưng tiền vẫn khớp; missing=1 nên FAIL. Một lỗi sai thuộc tính trên K có mặt, lỗi kia thiếu danh tính, không thể gom thành “tổng lệch”.

**Bài 6.** Lần lượt CURRENCY, KEY, UNIT_MATERIAL, EVENT_ID_CONFLICT, STALE_VERSION, KEY. Phải kiểm rows/versions/seen đều không đổi, vì exception sau một phần mutation vẫn là một hàm lỗi đối với hợp đồng đã hứa.

**Bài 7.** Tập current giữ một trạng thái/K; tập lịch sử giữ một bản ghi cho mỗi K cùng định danh phiên bản/cut được xác nhận. Cần chính sách thứ tự, xử lý xóa/tombstone, chọn phiên bản, phạm vi và liên hệ bằng chứng. Fixture không kiểm lưu bền, query lịch sử hoặc runtime SAP. Thiết kế lịch sử không đồng nghĩa cứ đưa version vào khóa current.

**Bài 8.** Một biên bản đáp ứng yêu cầu có thể viết như sau:

```text
Gói kiểm tra tổng hợp: K7-v1; grain item hiện hành.
K: source/client/company/year/document/item/ledger, giữ mã dạng chuỗi.
Ảnh cập nhật: full after-image; DELETE tường minh theo K và version.
amountMinor đi cùng currency; quantity đi cùng material và unit.
Baseline: 10 K, VND365000 và USD2500 minor.
Final: 9 K, VND393000 và USD3000 minor; R2 vắng, R9 zero còn.
Lượng cuối: M01/EA21, M02/KG7, M03/EA2, M04/EA4.
Bốn APPLIED; replay bốn DUPLICATE, fingerprint không đổi.
66 assert PASS gồm 16 sự kiện âm bị từ chối và các ca diff.
Snapshot chuẩn: missing=0, extra=0, changed=0; expected kê độc lập.
Metadata/provider/order/activation/quyền/hiệu năng SAP chưa xác minh.
PASS_LOGIC_FIXTURE, không phải phê duyệt triển khai; không thao tác hệ thật.
```

Biên bản phải giữ ranh giới cuối cùng vì PASS chỉ áp dụng các dữ kiện và thuật toán đã thử, không tự tạo bằng chứng ở tầng SAP.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một characteristic như status có thể là data field chứ không phải thành phần khóa?
2. Dữ liệu mẫu chưa có collision có đủ chứng minh K luôn duy nhất không? Cần thêm loại bằng chứng nào?
3. Tại sao cùng kiểu số và cùng độ dài chưa chứng minh amount hoặc quantity có đúng ngữ nghĩa?
4. Đổi một field thành InfoObject có tự bổ sung namespace còn thiếu của document không?
5. Vì sao DELETE và giữ một dòng amount zero không tương đương dù tổng có thể giống nhau?
6. Một event mới có version cao hơn, giữ nguyên amount nhưng đổi status: đó có nhất thiết là replay không?
7. Fingerprint giữ nguyên sau exception chứng minh điều gì, và không chứng minh điều gì về SAP thật?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Vai trò khóa do grain và quan hệ phụ thuộc quyết định, không phải nhãn characteristic. Nếu status thay đổi trên cùng item hiện hành, đưa nó vào K sẽ tạo hai danh tính thay vì sửa cùng một dòng.
2. Không. Mẫu chỉ chưa phản bác K trong phạm vi đã quan sát; cần định nghĩa đối tượng/provider, phạm vi namespace, hợp đồng duy nhất và dữ liệu đại diện cho các ngoại lệ. Không được lấy mười dòng làm chứng chỉ toàn miền.
3. Kiểu chỉ giới hạn biểu diễn. Tiền cần currency/scale; lượng cần đối tượng đo và unit, cùng quy tắc dấu/chuyển đổi. Một số lưu được vẫn có thể bị cộng hoặc trình bày sai nghĩa.
4. Không. InfoObject có thể chia sẻ ngữ nghĩa và quan hệ master nhưng không tự khôi phục company/year/source bị bỏ khỏi định danh. Phải chốt đầy đủ K và quy tắc liên hệ theo đúng đối tượng.
5. DELETE loại danh tính khỏi tập hiện hành; zero giữ một đối tượng còn tồn tại. Vì vậy phải so tập K và ý nghĩa nghiệp vụ, không suy xóa từ số tiền bằng không.
6. Không. Theo lab, replay đòi cùng eventId và cùng payload; event mới/version tăng có thể là sửa đổi hợp lệ không thay tiền. Chỉ so amount sẽ làm mất thay đổi status.
7. Nó chứng minh rows/versions/seen không đổi trong các ca bộ nhớ đã kiểm. Nó không xác nhận transaction, độ bền, song song, quyền hoặc cơ chế phục hồi SAP; các lớp đó cần bằng chứng riêng được phép thu thập.

</details>

## Checklist nghiệm thu

- [ ] Grain ghi rõ current, history hay snapshot; K7-v1 chỉ hứa một trạng thái hiện hành cho mỗi item.
- [ ] K có đủ source/client/company/year/document/item/ledger; mười baseline K khác nhau và mỗi phép bỏ thành phần đều lộ collision.
- [ ] Mã giữ primitive string, đúng miền/độ dài và số không đầu; không âm thầm ép số, đệm hoặc cắt chuỗi.
- [ ] status, material, amount và version không bị thêm vào K để né cập nhật; eventId/request được tách khỏi định danh nghiệp vụ.
- [ ] Hợp đồng amount–currency và quantity–material–unit đủ kiểu, miền, dấu và chính sách thiếu; scale lab không bị gán cho SAP thật.
- [ ] Lựa chọn fields/InfoObjects có yêu cầu ngữ nghĩa và bằng chứng áp dụng; metadata chưa có được ghi CHƯA XÁC MINH.
- [ ] E1→E4 dùng full after-image/DELETE đúng hợp đồng; E3 thay trọn nhóm material/unit/quantity, E4 bỏ số âm làm VND tăng 20000.
- [ ] Snapshot cuối đủ 9 K theo mục 10.1, R2 vắng và R9 zero còn; so mọi data/control field, không chỉ tổng.
- [ ] Tiền cuối VND393000 và USD3000 minor tách riêng; lượng M01/EA21, M02/KG7, M03/EA2, M04/EA4 khớp độc lập.
- [ ] Bốn replay trả DUPLICATE; 16 sự kiện âm bị từ chối và fingerprint rows/versions/seen không đổi trong oracle.
- [ ] Offset, mất zero, thay K giữ count/tổng và sai quantity đều bị diff phát hiện; expected không lấy từ chính hàm apply.
- [ ] Biên bản tách PASS_LOGIC_FIXTURE khỏi provider/order/activation/quyền/lưu bền/hiệu năng chưa kiểm; không có kết nối hoặc thay đổi SAP thật.

## Tài liệu tham khảo

Các trang dưới đây hỗ trợ khái niệm SAP, không phải nguồn dữ liệu chứng từ hoặc oracle. Tên trường và các quy tắc lab là thiết kế riêng; cần đối chiếu tài liệu đúng release trước mọi áp dụng ngoài bài học.

1. [SAP Learning — Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): key/data fields và semantic key trong Standard aDSO.
2. [SAP Learning — Create a Logical Data Model and a Detailed Data Model](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/create-a-logical-data-model-and-a-detailed-data-model): grain, chi tiết và lựa chọn mô hình.
3. [SAP Learning — Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): semantic/technical keys và ranh giới truy cập.
4. [SAP Learning — Introducing DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/introducing-datastore-objects-advanced-_c3654f29-5291-4f8c-8d51-113884eeb6a6): field-based, InfoObject-based và kết hợp.
5. [SAP Help — Currency Translation and Unit Conversion](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/bee906ebf56041fcbe2a3fb0315ab495.html): quan hệ amount/quantity với currency/unit; phạm vi SAP BW/4HANA 2023 SPS00, Modeling User Guide for SAP BPC 11.1 (Embedded), không dùng thay kiểm chứng release/kịch bản thực.
6. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): ảnh sau, additive image, hành vi cập nhật và thứ tự.
7. [SAP Learning — Using Transformation Rules](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-transformation-rules_d36d3738-909a-467d-b726-ab3d85a1edaf): ánh xạ, rule type, aggregation và currency/unit conversion.

