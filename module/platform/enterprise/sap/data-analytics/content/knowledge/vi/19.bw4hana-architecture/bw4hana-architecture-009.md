# Chuẩn bị dữ liệu chủ và thuộc tính cần cho báo cáo

> **Trọng tâm bài học:** Chuẩn bị khóa dữ liệu chủ, thuộc tính, text và hiệu lực để từng dòng chi phí được diễn giải đúng đối tượng và đúng câu hỏi thời gian. **Nguyên tắc cốt lõi:** Giữ nguyên chứng từ, tách tình trạng thiếu master khỏi thiếu text, rồi kiểm chứng cả mapping theo ID lẫn tổng theo tiền tệ; tổng khớp không thay thế bằng chứng phân loại đúng.

## Mục tiêu học tập

- Phân biệt characteristic, attribute và text; lựa chọn thông tin chỉ cần hiển thị với thông tin cần lọc, nhóm hoặc drilldown.
- Mô tả khóa định danh đầy đủ, compounding và khóa của phiên bản thuộc tính có hiệu lực.
- Tách ngày chứng từ, ngày khóa báo cáo và phiên bản dữ liệu chủ đã được sử dụng.
- Nhận diện mã chưa gán, mã chưa có dữ liệu chủ, khoảng hiệu lực bị thiếu và thuộc tính rỗng như những trường hợp khác nhau.
- Chứng minh việc bổ sung dữ liệu chủ không làm mất, nhân bản hoặc thay đổi giá trị dòng chứng từ.
- Giải thích vì sao hai kết quả phân bổ khác nhau đều có thể hợp lệ nếu chúng trả lời hai câu hỏi thời gian khác nhau.

## 1. Bối cảnh và phạm vi

Một báo cáo chi phí có thể khớp tổng tiền nhưng vẫn sai: cùng mã trung tâm chi phí được hiểu nhầm giữa hai nguồn, giao dịch tháng sáu bị phân loại theo tổ chức tháng bảy mà người đọc không biết, hoặc một dòng không có dữ liệu chủ bị loại khỏi kết quả. Chuẩn bị dữ liệu chủ vì vậy không phải việc thêm một cột tên cho đẹp. Đó là xác định đúng đối tượng, đúng quan hệ thuộc tính và đúng thời điểm diễn giải chứng từ.

Bài này thuộc phần kiến trúc BW/4HANA trong module **SAP_DATA_ANALYTICS**. Trọng tâm là chuẩn bị ngữ nghĩa dữ liệu chủ để xây dựng và kiểm chứng báo cáo từ chứng từ SAP. Sản phẩm học tập gồm hợp đồng dữ liệu chủ, bảng đối chiếu ở mức dòng chứng từ và một bộ kiểm tra tổng hợp ngoại tuyến. Không mở rộng sang triển khai Datasphere, Business Data Cloud hoặc SAP Analytics Cloud chỉ vì các nền tảng đó cùng xuất hiện trong phạm vi module.

**Ranh giới thực hành:** tất cả mã nguồn, client, controlling area, mã đối tượng, tên, ngày và số tiền bên dưới đều do bài học tự tạo. Không có dữ liệu sản xuất, địa chỉ máy chủ, tài khoản hoặc yêu cầu đăng nhập. Đoạn JavaScript chỉ xử lý mảng trong bộ nhớ; không kết nối SAP, không chạy SAP SQL, không tạo InfoObject, không nạp hoặc kích hoạt dữ liệu thật. Kết quả chạy đoạn mã không chứng minh rằng một hệ thống BW/4HANA đã được cấu hình, phân quyền hoặc vận hành đúng.

## 2. Bắt đầu từ câu hỏi báo cáo, không bắt đầu từ cột tên

Giả sử một nhóm kiểm soát chi phí cần xem số tiền theo đơn vị quản lý trung tâm chi phí. Yêu cầu nghe đơn giản nhưng chứa ít nhất bốn câu hỏi khác nhau:

| Câu hỏi của người đọc | Dữ liệu cần giữ | Điều không được suy diễn |
|---|---|---|
| Dòng chứng từ đã được ghi cho mã nào? | Mã gốc và ngữ cảnh định danh trong dòng chứng từ | Không thay mã gốc bằng tên hiện tại |
| Theo cơ cấu ngày 01-07, chi phí nằm ở đơn vị nào? | Thuộc tính có hiệu lực tại một ngày khóa chung | Không mặc định dùng ngày riêng của từng chứng từ |
| Tại ngày phát sinh, đơn vị nào chịu trách nhiệm? | Quan hệ lịch sử theo ngày liên quan hoặc giá trị đã lưu cùng chứng từ | Không coi dữ liệu chủ hiện tại là bằng chứng nguyên trạng quá khứ |
| Người dùng tiếng Việt nhìn thấy tên nào? | Text theo khóa đầy đủ và ngôn ngữ đã chọn | Không dùng tên làm khóa hoặc tự đổi sang tiếng khác mà không thông báo |

Trước khi thiết kế, hãy viết một câu hoàn chỉnh, chẳng hạn:

> Báo cáo giữ nguyên từng dòng chi phí và tiền tệ; phân nhóm trung tâm chi phí theo thuộc tính đơn vị có hiệu lực ngày 01-07-2026 trong snapshot dữ liệu chủ LAB-MD-01; ưu tiên text tiếng Việt, nếu thiếu thì hiển thị khóa đầy đủ và trạng thái thiếu text.

Câu trên là **quy ước bài tập**, không phải mặc định sản phẩm. Nó cho phép xác định đầu ra đúng mà không cần mở một hệ thống. Nếu yêu cầu đổi thành “theo cơ cấu tại ngày chứng từ”, phải đổi hợp đồng thời gian và kỳ vọng, không chỉ sửa nhãn tiêu đề.

Một tên đẹp không làm rõ được các quyết định này. Ngược lại, nếu khóa và thời gian đã đúng, báo cáo tạm hiển thị mã kèm cảnh báo thiếu text vẫn có thể đối chiếu được. Thứ tự ưu tiên ở đây là **định danh đúng → giá trị đúng → phân loại đúng → trình bày rõ**.

## 3. Nền tảng BW/4HANA cần biết

### 3.1. Characteristic, attribute và text

Characteristic là góc phân loại để đọc số liệu, ví dụ trung tâm chi phí hoặc sản phẩm. Dữ liệu chủ mô tả đối tượng; dữ liệu giao dịch ghi nhận nghiệp vụ. Trong khái niệm InfoObject của BW/4HANA, dữ liệu chủ và giao dịch được lưu tách, rồi kết hợp khi phân tích. Thuộc tính như đơn vị quản lý không đồng nghĩa với số tiền thực tế trên chứng từ. Cần chọn rõ giá trị nào đến từ giao dịch, giá trị nào đến từ dữ liệu chủ. [SAP Learning: Identify the Relationship Between Master Data and Transactional Data](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identify-the-relationship-between-master-data-and-transactional-data_a09a6a14-7c60-4e13-b9d4-1b6044164a0d).

Áp dụng vào tình huống tự tạo của bài:

| Thành phần | Ví dụ trong bài | Trách nhiệm ngữ nghĩa |
|---|---|---|
| Characteristic cơ sở | Mã trung tâm chi phí `000010` trong một ngữ cảnh cụ thể | Xác định đối tượng được phân tích |
| Attribute | Mã đơn vị quản lý `D_NEW`, mã người phụ trách `M_B` | Bổ sung cách mô tả hoặc phân nhóm đối tượng |
| Text | `Dịch vụ chung` | Giúp người đọc nhận ra đối tượng, không thay thế định danh |
| Key figure giao dịch | `amount` có dấu và `currency` | Giữ nguyên giá trị dòng chứng từ để đối chiếu |
| Dữ liệu kiểm soát của bài | `masterState`, `textState`, `snapshot` | Giải thích chất lượng và bối cảnh, không giả làm trường chuẩn SAP |

Không phải mọi characteristic đều nhất thiết có đủ thuộc tính, text và hierarchy. Trong phạm vi bài này, hierarchy không được dùng làm phép thay thế cho thuộc tính đơn vị. Một sơ đồ tổ chức nhiều cấp có thể là yêu cầu khác, nhưng không cần dựng cây chỉ để trả lời phép phân nhóm một cấp.

### 3.2. Display attribute khác navigation attribute

Trong BW, display attribute bổ sung thông tin khi hiển thị characteristic. Navigation attribute cho phép dùng thuộc tính để điều hướng như lọc hoặc drilldown; việc sử dụng còn liên quan đến việc cung cấp thuộc tính đó ở InfoProvider. Đừng hứa khả năng nhóm độc lập chỉ vì đã nhìn thấy một cột thuộc tính trong preview. [SAP Help: Attribute](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/98f6db367328436ca0f7bda117cbc050.html).

Trong hợp đồng bài tập, `manager` chỉ giúp nhận biết ai phụ trách, còn `department` là trục nhóm và lọc. Từ yêu cầu này, đề xuất ngữ nghĩa là manager ở vai trò hiển thị, department ở vai trò điều hướng. Đây là đề xuất thiết kế trên giấy, chưa phải thao tác bật thuộc tính trong BW.

Có thể kiểm tra yêu cầu bằng hai câu:

1. Nếu bỏ mã trung tâm chi phí khỏi hàng, người dùng vẫn cần xem tổng theo đơn vị không?
2. Nếu người dùng chỉ chọn `D_NEW`, báo cáo có phải chỉ giữ các dòng thuộc nhóm đó theo chính sách thời gian đã chốt không?

Nếu có, dữ liệu không chỉ đóng vai trò một nhãn đính kèm. Cần đặc tả khả năng phân nhóm và lọc, cùng các ca thiếu dữ liệu. Đổi loại thuộc tính để giải quyết giao diện mà không kiểm tra ngữ nghĩa thời gian có thể làm báo cáo trông đúng nhưng trả lời sai câu hỏi.

### 3.3. Khóa nghiệp vụ không phải SID

Tài liệu SAP mô tả SID là khóa thay thế nội bộ; compounding đưa các characteristic cha vào khóa để phân biệt giá trị vốn chưa duy nhất. Thuộc tính, text và các thành phần dữ liệu chủ có cấu trúc lưu trữ riêng. Bài này chỉ dùng ý nghĩa định danh và quan hệ, không truy cập trực tiếp những bảng nội bộ đó. [SAP Learning: Explore Tables of a Master Data-Bearing Characteristic](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/explore-tables-of-a-master-data-bearing-characteristic_d4d5bbeb-84c6-4674-ad1b-b433c424868c).

Một số nguyên trong fixture không bao giờ được gọi là SID của SAP. Khi đối chiếu giữa hai môi trường, phải sử dụng khóa nghiệp vụ cùng quy tắc chuẩn hóa đã thống nhất; không suy rằng hai SID bằng nhau hoặc khác nhau là đủ chứng minh hai đối tượng giống nhau hay khác nhau.

## 4. Hợp đồng dữ liệu chủ trước khi chuẩn bị dữ liệu

Một hợp đồng tốt mô tả được cách giải thích từng dòng, không chỉ danh sách trường. Với báo cáo trong bài, có thể dùng bảng sau:

| Nội dung | Quyết định cụ thể của fixture | Lý do kiểm tra |
|---|---|---|
| Grain giao dịch | Một dòng tổng hợp đại diện chứng từ, có `id` duy nhất trong fixture | Biết đơn vị cần bảo toàn sau enrichment |
| Grain đối tượng chủ | Bộ bốn `source`, `client`, `area`, `cc` | Không nhầm mã địa phương giữa các ngữ cảnh |
| Grain phiên bản thuộc tính | Khóa đối tượng cộng khoảng `from`–`to` | Một đối tượng có thể đổi quan hệ theo thời gian |
| Khoảng hiệu lực | Hai đầu đều được bao gồm; ngày dạng ISO `YYYY-MM-DD` | Kiểm tra chính xác ngày giao ranh |
| Ngày khóa mặc định của bài | `2026-07-01` | Không phụ thuộc ngày máy đang chạy |
| Text | Không phụ thuộc thời gian trong fixture; có phụ thuộc ngôn ngữ | Tách bài toán text khỏi phiên bản thuộc tính |
| Ngôn ngữ mong muốn | `vi`, là mã quy ước của fixture | Không suy mã kỹ thuật tương ứng trong SAP |
| Text thiếu | Giữ dòng, hiện khóa đầy đủ, ghi nguyên nhân | Không âm thầm loại hoặc đổi định danh |
| Thuộc tính đơn vị thiếu | Nhóm kỹ thuật có nhãn nguyên nhân riêng | Không trộn lỗi chất lượng với đơn vị nghiệp vụ hợp lệ |
| Tiền tệ | VND và USD tách riêng, không quy đổi | Không tạo “tổng tiền” vô nghĩa giữa hai đồng tiền |
| Số tiền | Số nguyên theo đơn vị đã nêu, có dấu | Giữ dòng điều chỉnh âm và dòng bằng không |
| Phiên bản tham chiếu | `LAB-MD-01` hoặc `LAB-MD-02` | Lặp lại được kết quả và giải thích cập nhật đến muộn |

Các tên `source`, `client`, `area`, `cc`, `department` là trường minh họa, không phải tuyên bố ánh xạ một-một sang mọi extractor, CDS view hay InfoObject chuẩn. Trong dự án thật, mỗi ánh xạ cần nguồn định nghĩa được phê duyệt. Không đoán khóa từ nhãn màn hình hoặc từ việc một vài dòng mẫu tình cờ không trùng.

Hợp đồng cần có chủ sở hữu nghiệp vụ cho định nghĩa đơn vị, người chịu trách nhiệm dữ liệu chủ cho bản ghi thiếu, và người xây báo cáo cho cách trình bày. “Nhờ đội kỹ thuật sửa tên” không đủ nếu vấn đề thật là hai đối tượng khác nhau bị gộp thành một khóa.

## 5. Compounding và ba loại khóa phải tách biệt

### 5.1. Định danh đầy đủ

Trong fixture, mã `000010` xuất hiện ở nhiều nguồn, client và controlling area. Bài quy định một đối tượng được nhận diện bằng:

```text
K_entity = [source, client, area, cc]
Ví dụ:
["E1", "100", "A10", "000010"]
["E1", "100", "B20", "000010"]
["E2", "100", "A10", "000010"]
["E1", "200", "A10", "000010"]
```

Bốn bộ trên là bốn đối tượng khác nhau trong bài. Đây là thiết kế namespace học tập nhằm làm lộ xung đột; không khẳng định cost center trong mọi triển khai phải compound đúng cả bốn thành phần này. SAP cho phép dùng compounding khi characteristic chưa thể xác định duy nhất. Phải chọn thành phần theo mô hình thật, không thêm cha chỉ vì “càng nhiều càng chắc”. [SAP Help: Editing General Settings](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/88a51330c046426091f3730d0c42c0de.html?version=latest).

Nếu chỉ nối theo `cc`, một phép tra cứu “lấy bản đầu” vẫn có thể trả đúng số dòng và đúng tổng tiền. Sai lầm nằm ở chỗ gắn tên và đơn vị của đối tượng thứ nhất cho các đối tượng còn lại. Vì thế, kiểm tra tổng không phát hiện đầy đủ lỗi compounding.

### 5.2. Khóa phiên bản có hiệu lực

Một đối tượng có thể có nhiều phiên bản thuộc tính, nhưng tại một ngày cho trước, hợp đồng bài yêu cầu không quá một phiên bản khớp:

```text
K_attribute_version = [source, client, area, cc, from, to]
K_text              = [source, client, area, cc, language]
K_fact              = id, chỉ trong fixture nhỏ này
K_report_context    = [snapshot, mode, keyDate, language, scope]
```

`K_attribute_version` cho biết grain dữ liệu đầu vào của bài, không phải định nghĩa khóa vật lý bảng SAP. Hai khoảng khác nhau vẫn có thể chồng lấn dù khóa phiên bản không trùng hệt. Do đó cần cả kiểm tra trùng bản ghi lẫn kiểm tra chồng khoảng, không chỉ một ràng buộc unique đơn giản.

Text không phụ thuộc thời gian trong bài nên khóa text không có ngày. Nếu dự án yêu cầu text đổi theo thời gian, hợp đồng phải thêm hiệu lực và kiểm tra tính duy nhất tại ngày chọn. Không ghép tùy tiện một bảng text nhiều ngày vào một dòng giao dịch rồi dùng `DISTINCT` để che nhân bản.

### 5.3. Chuẩn hóa không được phá định danh

Các mã trong fixture được giữ ở dạng chuỗi, kể cả `000010` và client `100`. Không ép `cc` sang số rồi biến nó thành `10`; không tự bỏ số không đầu, đổi hoa thường hoặc trim tùy ý nếu chưa có hợp đồng chuyển đổi. Chuyển đổi phải có cùng quy tắc ở hai phía và phải giữ được dấu vết giá trị đầu vào.

Đoạn kiểm tra sử dụng `JSON.stringify` một mảng thành phần làm khóa bộ nhớ. Cách này tránh xung đột do nối chuỗi không có quy tắc escape, ví dụ hai bộ `AB|C, D` và `AB, C|D`. Chuỗi JSON ở đây chỉ là cơ chế kỹ thuật của bài, không phải định dạng khóa phải nạp vào BW.

Với mã rỗng, không tạo nhầm một đối tượng thật có text “Chưa gán”. Ta giữ mã rỗng trên fact và biểu diễn trạng thái riêng. Tương tự, không dùng nhãn `D_NEW` như khóa thay cho cả trung tâm chi phí: một đơn vị có thể quản lý nhiều trung tâm, và quan hệ đó có thể đổi.

## 6. Thời gian: ngày nào đang quyết định thuộc tính?

### 6.1. Ba trục thời gian độc lập

| Trục | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Ngày trên giao dịch | F01 có `date = 2026-06-30` | Dòng chi phí thuộc ngày nghiệp vụ nào trong fixture? |
| Hiệu lực nghiệp vụ của thuộc tính | `D_OLD` đến 30-06, `D_NEW` từ 01-07 | Đối tượng thuộc đơn vị nào tại ngày được chọn? |
| Phiên bản dữ liệu chủ đã biết | LAB-MD-01 chưa có mã `000020`, LAB-MD-02 có | Lần đối chiếu này sử dụng bộ dữ liệu tham chiếu nào? |

Thêm ngày tải thật vào dự án không làm nó tự động trở thành ngày có hiệu lực nghiệp vụ. Một bản ghi đến hôm nay có thể được chủ dữ liệu xác nhận hiệu lực từ đầu kỳ. Ngược lại, có hiệu lực từ đầu kỳ không có nghĩa báo cáo đã biết bản ghi đó ở lần chạy trước.

Fixture chỉ lưu hai snapshot bất biến do người học lựa chọn. Nó **không triển khai bitemporal**, không lưu mọi lịch sử sửa đổi và không suy ra “hệ thống biết gì vào một thời điểm thực” ngoài hai bộ đã cho.

### 6.2. Ngày khóa chung không phải ngày từng chứng từ

Một BW Query có key date dùng để chọn dữ liệu chủ phụ thuộc thời gian; tài liệu SAP nêu mặc định có thể là ngày chạy query và có thể chỉ định ngày cố định hoặc biến. Vì thế, điều kiện lọc giao dịch theo tháng không tự động đồng nghĩa chọn thuộc tính riêng theo từng ngày trong tháng. [SAP Learning: Creating Simple Queries](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/creating-simple-queries_c7050a49-817d-4b2e-943c-c4ab8636be4e).

Bài dùng hai chế độ rõ ràng:

- `KEY_DATE`: tra mọi dòng với cùng `2026-07-01`. F01 ngày 30-06 vẫn được nhóm `D_NEW` nếu đối tượng có `D_NEW` hiệu lực ở ngày khóa.
- `POSTING_DATE`: tra riêng từng dòng theo `date`. F01 được nhóm `D_OLD`; F02 ngày 01-07 được nhóm `D_NEW`.

Tên `POSTING_DATE` là tên chế độ JavaScript của bài. Nó không phải một công tắc mặc định biến mọi navigation attribute thành quan hệ theo ngày chứng từ trong BW.

SAP phân biệt các cách nhìn lịch sử, hiện tại và theo key date; tài liệu cũng trình bày temporal join với dữ liệu chủ phụ thuộc thời gian trong CompositeProvider để xử lý quan hệ theo ngày của đối tác join. Lựa chọn đó cần mô hình phù hợp, không chỉ thay tiêu đề cột. [SAP Learning: Identify Tracking History Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identify-tracking-history-scenarios_b98a1395-4f8c-44c1-915d-0d977c6b0d73).

Trong bài, phép so khoảng ngoại tuyến chỉ làm rõ câu trả lời mong muốn. Nó không mô phỏng đầy đủ temporal join của CompositeProvider, Analytic Engine, cache, aggregate, SID hoặc logic dẫn xuất key date của SAP.

### 6.3. Lịch sử đã ghi và lịch sử được tái dựng

Cột `postedDept` trong fixture là giá trị giả định đã đi cùng chứng từ. Không dùng cột đó để tra dữ liệu chủ; nó phục vụ giải thích yêu cầu khác nhau.

Có ba khả năng cần phân biệt:

1. Giữ phân loại đã lưu trên giao dịch: đọc `postedDept` và chấp nhận nó như dữ kiện nguyên trạng của fixture.
2. Tái dựng theo hiệu lực: tra master bằng ngày của giao dịch và snapshot đã chọn.
3. Tái trình bày theo một ngày khóa chung: tra master bằng ngày khóa cho mọi dòng.

Khả năng thứ hai không bảo đảm trùng khả năng thứ nhất. Nếu sau này phát hiện dữ liệu chủ quá khứ bị sai và sửa hồi tố, kết quả tái dựng có thể đổi còn giá trị đã ghi trong giao dịch không đổi. Không được gọi một trong hai là “sự thật duy nhất” nếu chưa nói đang bảo toàn nguyên trạng chứng từ hay đang áp dụng tri thức đã được hiệu chỉnh.

### 6.4. Biên hiệu lực

Fixture quy ước `from <= ngày chọn <= to` và dùng ngày, không dùng timestamp. Với một đối tượng:

```text
D_OLD: 2026-01-01 đến 2026-06-30
D_NEW: 2026-07-01 đến 2026-12-31
```

Ngày 30-06 phải chọn `D_OLD`; ngày 01-07 phải chọn `D_NEW`. Không đổi âm thầm sang khoảng nửa mở. Nếu dùng timestamp trong dự án, cần quyết định timezone và biên thời gian riêng; bài không mở rộng bằng cách gắn `23:59:59` vào ngày cuối.

Khoảng trống không phải chồng lấn. Khoảng trống làm thiếu phiên bản tại ngày cần dùng; chồng lấn tạo nhiều phiên bản cùng hợp lệ. Bài giữ dòng fact có khoảng trống và gắn trạng thái để thấy tác động, nhưng **từ chối** bộ master chồng lấn thay vì chọn tùy tiện bản mới nhất.

## 7. Thiếu dữ liệu không chỉ có một loại “chưa gán”

Trong ví dụ SAP về cách nhìn theo key date, một đối tượng chưa được đăng ký tại ngày chọn có thể có thuộc tính hiển thị Not assigned, ký hiệu `#`. Không nên đọc riêng ký hiệu đó thành một chẩn đoán duy nhất cho mọi lỗi dữ liệu. [SAP Learning: Identify Tracking History Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identify-tracking-history-scenarios_b98a1395-4f8c-44c1-915d-0d977c6b0d73).

Bài chủ động tách trạng thái để điều tra dễ hơn:

| Trạng thái của bài | Điều kiện chính xác | Ví dụ | Cách xử lý trong báo cáo học tập |
|---|---|---|---|
| `UNASSIGNED` | Fact có `cc` là chuỗi rỗng | F07 | Giữ dòng, nhóm `@UNASSIGNED` |
| `MISSING_MASTER` | Có mã, không có bất kỳ phiên bản master cho khóa đầy đủ | F06 trong LAB-MD-01 | Giữ dòng, nhóm `@MISSING_MASTER` |
| `NO_VALID_INTERVAL` | Có master cho khóa nhưng không có khoảng chứa ngày chọn | F11 ở ngày khóa 01-07 | Giữ dòng, nhóm `@NO_VALID_INTERVAL` |
| `VALID` và thuộc tính `EMPTY` | Có đúng một master hiệu lực nhưng `department = null` | F08 | Giữ dòng, nhóm `@EMPTY_ATTRIBUTE` |
| `VALID` và thuộc tính `PRESENT` | Có phiên bản hợp lệ và có đơn vị | F02 | Nhóm theo mã đơn vị nghiệp vụ |
| Text thiếu ngôn ngữ | Có text của khóa nhưng không có `vi` | F12 | Hiện khóa, trạng thái `KEY_FALLBACK_LANGUAGE` |
| Không có text | Không có bản ghi text cho khóa | F06 ở snapshot đầu | Hiện khóa, trạng thái `KEY_FALLBACK_NO_TEXT` |

Các mã bắt đầu `@` và các trạng thái viết hoa trong bảng là **do bài định nghĩa**, không phải danh sách mã chuẩn SAP. Prefix `@` được dành riêng, không cho phép xuất hiện trong mã đơn vị nghiệp vụ của fixture để tránh va chạm nhãn.

Thiếu text và thiếu master là hai trục riêng. F11 có text tiếng Việt nhưng không có phiên bản thuộc tính hiệu lực vào 01-07. Tên có thể hiển thị được trong khi phân nhóm vẫn phải cảnh báo. Ngược lại, F12 có master hợp lệ và đơn vị `D_IT` nhưng không có text tiếng Việt. Không hạ nó thành “mất dữ liệu chủ” chỉ vì tên không đẹp.

Trong vận hành thật, chính sách cho phép xuất bản báo cáo khi còn số tiền chưa phân loại phải được nghiệp vụ chấp thuận. Quy tắc giữ dòng của bài là cách làm lộ sai lệch để học và đối chiếu; nó không tự cho phép phát hành báo cáo tài chính hoặc bỏ qua kiểm tra dữ liệu chủ của một hệ thống.

## 8. Chuẩn bị bộ tham chiếu và bằng chứng sẵn sàng

### 8.1. Tách nhận dữ liệu khỏi khả năng sử dụng

Một yêu cầu dữ liệu chủ có thể đã được nhận mà chưa phải bộ có thể sử dụng cho báo cáo. BW/4HANA có cách cập nhật chuẩn và enhanced master data update; cách enhanced có bước inbound/activation và cập nhật các bảng liên quan khi kích hoạt. Không được áp quy trình kích hoạt kiểu BW cũ cho mọi trường hợp. [SAP Learning: Working with InfoObjects](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-infoobjects_db9abb8f-259b-4364-a87a-1e1b414de0fc).

Ở mức chuẩn bị, hãy yêu cầu bằng chứng phù hợp với đường nạp thực tế thay vì một câu “load xanh rồi”. Bài không đưa lệnh kích hoạt. Sơ đồ dưới đây là luồng kiểm tra học tập, không phải process chain SAP:

```mermaid
flowchart TD
    A["Chốt câu hỏi, snapshot, scope và ngôn ngữ"] --> B["Khóa đúng kiểu và đủ namespace"]
    B --> C{"Master hoặc text mâu thuẫn?"}
    C -->|Có| D["Dừng: chồng khoảng hoặc trùng khóa text"]
    C -->|Không| E{"Chọn ngày tra thuộc tính"}
    E -->|KEY_DATE| F["Dùng ngày khóa chung"]
    E -->|POSTING_DATE| G["Dùng ngày riêng từng chứng từ"]
    F --> H["Tra thuộc tính và text độc lập"]
    G --> H
    H --> I{"Có đúng một master hiệu lực?"}
    I -->|Có| J["Phân nhóm đơn vị hoặc EMPTY_ATTRIBUTE"]
    I -->|Không| K["Giữ fact và phân loại nguyên nhân thiếu"]
    J --> L["So ID, payload, mapping và tổng tiền tệ"]
    K --> L
    L --> M{"Tất cả bất biến và kỳ vọng khớp?"}
    M -->|Không| N["Giữ sai lệch để điều tra đúng lớp"]
    M -->|Có| O["Bàn giao kết quả offline cùng ngoại lệ còn lại"]
```

Các node là bước suy luận trên fixture, không phải trạng thái tải hoặc lệnh SAP. Nhánh không có master giữ fact để phơi bày ngoại lệ; nhánh master mâu thuẫn dừng trước khi diễn giải. Hai nhánh không được gộp thành một quy tắc “cứ lấy bản mới nhất”.

### 8.2. Bộ bằng chứng tối thiểu

| Bằng chứng | Cần nhìn thấy | Không đủ nếu chỉ có |
|---|---|---|
| Hợp đồng định danh | Danh sách thành phần khóa và quy tắc giữ số không đầu | Tên trường `Cost Center` |
| Phủ dữ liệu chủ | Mỗi khóa fact có trạng thái tại ngày cần dùng | Tổng số dòng master lớn hơn số mã fact |
| Tính duy nhất | Không có hai phiên bản cùng hợp lệ tại ngày bất kỳ được xét | `COUNT DISTINCT cc` |
| Text | Khóa đầy đủ, ngôn ngữ, quy tắc thiếu text | Một ảnh có vài tên tiếng Việt |
| Đối chiếu giao dịch | Đủ ID, payload và tiền tệ trước/sau | Chỉ một tổng tiền cuối trang |
| Cập nhật đến muộn | Snapshot trước/sau, ID bị đổi nhóm, tổng tiền bất biến | Chạy lại báo cáo mà không biết bộ master nào |
| Phân quyền | Phạm vi dữ liệu được phép cùng bằng chứng kiểm tra riêng | Ẩn cột hoặc thêm filter giao diện |

Dữ liệu chủ có thể thay đổi cấu trúc hoặc giá trị; thêm thuộc tính mới không làm dữ liệu cũ tự có giá trị đúng. Tài liệu SAP lưu ý phải nạp dữ liệu để điền các trường bổ sung và có hạn chế khi thay đổi định nghĩa đang có dữ liệu. Đừng chữa một bài toán khóa bằng sửa mô hình tùy tiện trên hệ thống. [SAP Learning: Implement Changes to Master Data](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/implement-changes-to-master-data_a2d99ba5-2ae8-462b-8529-c791aa587463).

## 9. Fixture tổng hợp: chi phí theo trung tâm chi phí

### 9.1. Quy ước đọc dữ liệu

Các bảng bên dưới là toàn bộ dữ liệu đầu vào của bài. Chúng không được trích xuất từ SAP. `E1`, `E2` không phải tên hay địa chỉ hệ thống thật. `amount` là số nguyên theo **đơn vị VND hoặc USD đúng như cột currency**, không dùng đơn vị nghìn. `id` F01–F12 chỉ duy nhất trong fixture, không phải khóa chứng từ chuẩn cho một hệ thống SAP.

`area` đóng vai trò controlling area giả lập. `postedDept` là phân loại giả định đã ghi trên giao dịch, chỉ dùng ở câu hỏi so sánh lịch sử. Dấu `∅` trong bảng là cách trình bày chuỗi rỗng đối với `cc`/`postedDept`, và `null` đối với thuộc tính được ghi rõ. Mã nguồn bên dưới thể hiện chính xác các giá trị này.

### 9.2. Mười hai dòng giao dịch bất biến

| ID | source | client | area | cc | date | amount | currency | postedDept |
|---|---|---|---|---|---|---:|---|---|
| F01 | E1 | 100 | A10 | 000010 | 2026-06-30 | 10000 | VND | D_OLD |
| F02 | E1 | 100 | A10 | 000010 | 2026-07-01 | 20000 | VND | D_NEW |
| F03 | E1 | 100 | A10 | 000010 | 2026-07-02 | -2000 | VND | D_NEW |
| F04 | E1 | 100 | B20 | 000010 | 2026-07-01 | 7000 | VND | D_OPS |
| F05 | E2 | 100 | A10 | 000010 | 2026-07-01 | 3000 | VND | D_EXT |
| F06 | E1 | 100 | A10 | 000020 | 2026-07-01 | 5000 | VND | D_LAB |
| F07 | E1 | 100 | A10 | ∅ | 2026-07-01 | 4000 | VND | ∅ |
| F08 | E1 | 100 | A10 | 000030 | 2026-07-01 | 0 | VND | D_ADMIN |
| F09 | E1 | 100 | A10 | 000010 | 2026-07-03 | 900 | USD | D_NEW |
| F10 | E1 | 200 | A10 | 000010 | 2026-07-01 | 6000 | VND | D_200 |
| F11 | E1 | 100 | A10 | 000040 | 2026-07-01 | 2000 | VND | D_FUT |
| F12 | E1 | 100 | A10 | 000050 | 2026-07-01 | 1500 | VND | D_IT |

F03 là dòng âm độc lập trong fixture. Không gộp nó vào F02 trước khi chứng minh bảo toàn từng dòng. F08 có giá trị bằng không nhưng vẫn là một dòng cần được giải thích. Nếu loại F08, tổng không đổi nhưng báo cáo chi tiết không còn đủ.

### 9.3. Snapshot LAB-MD-01: thuộc tính

| source | client | area | cc | from | to | department | manager |
|---|---|---|---|---|---|---|---|
| E1 | 100 | A10 | 000010 | 2026-01-01 | 2026-06-30 | D_OLD | M_A |
| E1 | 100 | A10 | 000010 | 2026-07-01 | 2026-12-31 | D_NEW | M_B |
| E1 | 100 | B20 | 000010 | 2026-01-01 | 2026-12-31 | D_OPS | M_C |
| E2 | 100 | A10 | 000010 | 2026-01-01 | 2026-12-31 | D_EXT | M_D |
| E1 | 100 | A10 | 000030 | 2026-01-01 | 2026-12-31 | null | M_E |
| E1 | 200 | A10 | 000010 | 2026-01-01 | 2026-12-31 | D_200 | M_F |
| E1 | 100 | A10 | 000040 | 2026-08-01 | 2026-12-31 | D_FUT | M_G |
| E1 | 100 | A10 | 000050 | 2026-01-01 | 2026-12-31 | D_IT | M_H |

Có tám phiên bản cho bảy khóa đối tượng; không có `000020`. Đối tượng `000040` đã tồn tại trong bộ master nhưng chưa có phiên bản hiệu lực vào tháng bảy. `000030` có master hiệu lực nhưng department thật sự là `null` trong dữ liệu của bài.

### 9.4. Snapshot LAB-MD-01: text độc lập

| source | client | area | cc | language | label |
|---|---|---|---|---|---|
| E1 | 100 | A10 | 000010 | vi | Dịch vụ chung |
| E1 | 100 | A10 | 000010 | en | Shared Services |
| E1 | 100 | B20 | 000010 | vi | Vận hành |
| E2 | 100 | A10 | 000010 | vi | Đối tác |
| E1 | 100 | A10 | 000030 | vi | Hỗ trợ |
| E1 | 200 | A10 | 000010 | vi | Nhóm client 200 |
| E1 | 100 | A10 | 000040 | vi | Dự án tương lai |
| E1 | 100 | A10 | 000050 | en | Technology |

Có hai ngôn ngữ cho đối tượng E1/100/A10/000010. Đây là hai text hợp lệ, không phải hai đối tượng. Nếu join không hạn chế ngôn ngữ rồi cộng tiền, các fact của đối tượng này bị nhân đôi. F12 chỉ có text tiếng Anh: hợp đồng bài **không tự fallback sang tiếng Anh**, mà hiển thị khóa đầy đủ.

### 9.5. Snapshot LAB-MD-02: dữ liệu chủ đến muộn

LAB-MD-02 giữ toàn bộ thuộc tính và text của LAB-MD-01, rồi thêm đúng:

```text
Attribute:
E1 / 100 / A10 / 000020
from = 2026-01-01; to = 2026-12-31
department = D_LAB; manager = M_I

Text:
E1 / 100 / A10 / 000020 / vi / Phòng thí nghiệm
```

Không sửa một fact nào. F06 được giải thích đầy đủ hơn trong snapshot thứ hai; nó không phải giao dịch mới và không được cộng thêm một lần. Việc thêm bản ghi hồi tố này là dữ kiện giả định của bài, không phải quyền thay đổi dữ liệu chủ thật.

## 10. Tính tay đầu ra trước khi chạy kiểm tra

### 10.1. Tổng gốc và các bất biến

Với 11 dòng VND:

```text
10000 + 20000 - 2000 + 7000 + 3000 + 5000
+ 4000 + 0 + 6000 + 2000 + 1500 = 56500 VND

USD có một dòng: 900 USD
Số dòng: 12; số ID duy nhất: 12
Tổng trị tuyệt đối của VND: 60500 VND
```

Không cộng `56500 + 900` để gọi là tổng chi phí. Tổng trị tuyệt đối giúp nhìn thấy mức vận động nhưng cũng không thay cho kiểm tra từng dòng. Nếu F01 tăng 100 và F02 giảm 100, cả tổng có dấu lẫn số dòng đều có thể không đổi.

### 10.2. Kỳ vọng ở LAB-MD-01, KEY_DATE = 2026-07-01, language = vi

| ID | masterState | attributeState | Nhóm department | textState |
|---|---|---|---|---|
| F01 | VALID | PRESENT | D_NEW | EXACT |
| F02 | VALID | PRESENT | D_NEW | EXACT |
| F03 | VALID | PRESENT | D_NEW | EXACT |
| F04 | VALID | PRESENT | D_OPS | EXACT |
| F05 | VALID | PRESENT | D_EXT | EXACT |
| F06 | MISSING_MASTER | NOT_APPLICABLE | @MISSING_MASTER | KEY_FALLBACK_NO_TEXT |
| F07 | UNASSIGNED | NOT_APPLICABLE | @UNASSIGNED | NOT_APPLICABLE |
| F08 | VALID | EMPTY | @EMPTY_ATTRIBUTE | EXACT |
| F09 | VALID | PRESENT | D_NEW | EXACT |
| F10 | VALID | PRESENT | D_200 | EXACT |
| F11 | NO_VALID_INTERVAL | NOT_APPLICABLE | @NO_VALID_INTERVAL | EXACT |
| F12 | VALID | PRESENT | D_IT | KEY_FALLBACK_LANGUAGE |

F01 được nhóm `D_NEW` là có chủ ý vì đang trả lời theo ngày khóa chung. Không “sửa” nó về `D_OLD` nếu hợp đồng chưa đổi. F11 có text EXACT không làm thuộc tính trở thành hợp lệ. F08 phải xuất hiện ngay cả khi số tiền là không.

| currency | department | Số dòng | Tổng amount |
|---|---|---:|---:|
| VND | D_NEW | 3 | 28000 |
| VND | D_OPS | 1 | 7000 |
| VND | D_EXT | 1 | 3000 |
| VND | @MISSING_MASTER | 1 | 5000 |
| VND | @UNASSIGNED | 1 | 4000 |
| VND | @EMPTY_ATTRIBUTE | 1 | 0 |
| VND | D_200 | 1 | 6000 |
| VND | @NO_VALID_INTERVAL | 1 | 2000 |
| VND | D_IT | 1 | 1500 |
| USD | D_NEW | 1 | 900 |

Trong bài, số tiền VND chưa có nhóm đơn vị hợp lệ là `5000 + 4000 + 0 + 2000 = 11000`. Đây là tổng **bốn trạng thái** cần xử lý, không phải một đơn vị kinh doanh tên “Unknown”. Tỷ lệ tiền này là `11000 / 56500 ≈ 19,47%` của tổng VND có dấu trong fixture; tỷ lệ đó chỉ mang tính mô tả ở đây. Với tập có tổng gần không hoặc bù trừ âm lớn, tỷ lệ theo tổng có dấu có thể gây hiểu nhầm; luôn giữ cả số dòng, tiền theo trạng thái và định nghĩa mẫu số.

### 10.3. Đổi chế độ thời gian

Ở `POSTING_DATE`, chỉ F01 đổi từ `D_NEW` sang `D_OLD` trong dữ liệu hiện có. VND `D_OLD = 10000`, `D_NEW = 18000`. Các nhóm khác giữ nguyên; tổng VND vẫn 56500, USD vẫn 900. Việc đổi phân bổ không phải bằng chứng mất tiền.

Ngày khóa 30-06 sẽ đưa cả F01, F02, F03 và F09 vào `D_OLD`, kể cả các fact tháng bảy. Đây là tác dụng của ngày khóa chung, không phải phép lọc ngày giao dịch. Ngày khóa 01-08 làm F11 có `D_FUT`; fact vẫn mang ngày 01-07 và số tiền 2000.

### 10.4. Đổi snapshot, không đổi fact

Với LAB-MD-02 và cùng KEY_DATE 01-07:

- F06 đổi từ `MISSING_MASTER` sang `VALID`, thuộc tính `PRESENT`, nhóm `D_LAB`, text `Phòng thí nghiệm`.
- Nhóm `@MISSING_MASTER` 5000 biến mất; nhóm `D_LAB` 5000 xuất hiện.
- Tiền chưa có nhóm đơn vị hợp lệ còn `4000 + 0 + 2000 = 6000 VND` trên ba dòng.
- Vẫn 12 dòng, 12 ID, 56500 VND và 900 USD; payload gốc của F06 và mọi fact khác không đổi.

Nếu thấy 13 dòng sau khi master đến, đó không phải “đã bổ sung dữ liệu chủ thành công”. Cần tìm đường đã append lại fact hoặc tạo nhiều kết quả cho một fact.

## 11. Bộ kiểm tra ngoại tuyến tự chứa

### 11.1. Cách sử dụng và giới hạn

Đoạn mã dưới đây dùng JavaScript chuẩn và module `node:assert/strict` đi kèm Node.js. Có thể đọc như đặc tả thực thi hoặc chạy nguyên khối bằng Node trong môi trường học tập được phép. Không cần package bên ngoài, không tải thư viện, không đọc tệp, không ghi tệp, không dùng mạng, credential hay đồng hồ hệ thống. Dữ liệu fixture được khai báo ngay trong khối.

Mã chủ động kiểm tra đầu vào, bảo toàn fact, kết quả theo ID, tổng nhóm và các biến thể sai. Nó không phải transformation, ABAP, SAP HANA SQL hay mã triển khai BW. Các bài kiểm tra phạm vi ở cuối chỉ minh họa subset ngoại tuyến, **không xác nhận Analysis Authorization**.

Các expected mapping và tổng nhóm là hằng số tính trước ở phần 10, không được sinh lại bằng chính thuật toán tra cứu đang kiểm tra. Nhờ vậy, nếu thuật toán dùng sai khóa hoặc sai ngày, nó không tự tạo ra đáp án giống lỗi của mình.

```javascript
// INERT_SYNTHETIC_MASTERDATA_ORACLE_V1
'use strict';
const assert = require('node:assert/strict');
const facts = [
  ['F01','E1','100','A10','000010','2026-06-30',10000,'VND','D_OLD'],
  ['F02','E1','100','A10','000010','2026-07-01',20000,'VND','D_NEW'],
  ['F03','E1','100','A10','000010','2026-07-02',-2000,'VND','D_NEW'],
  ['F04','E1','100','B20','000010','2026-07-01',7000,'VND','D_OPS'],
  ['F05','E2','100','A10','000010','2026-07-01',3000,'VND','D_EXT'],
  ['F06','E1','100','A10','000020','2026-07-01',5000,'VND','D_LAB'],
  ['F07','E1','100','A10','','2026-07-01',4000,'VND',''],
  ['F08','E1','100','A10','000030','2026-07-01',0,'VND','D_ADMIN'],
  ['F09','E1','100','A10','000010','2026-07-03',900,'USD','D_NEW'],
  ['F10','E1','200','A10','000010','2026-07-01',6000,'VND','D_200'],
  ['F11','E1','100','A10','000040','2026-07-01',2000,'VND','D_FUT'],
  ['F12','E1','100','A10','000050','2026-07-01',1500,'VND','D_IT']
].map(([id,source,client,area,cc,date,amount,currency,postedDept]) =>
  ({id,source,client,area,cc,date,amount,currency,postedDept}));
const master1 = [
  ['E1','100','A10','000010','2026-01-01','2026-06-30','D_OLD','M_A'],
  ['E1','100','A10','000010','2026-07-01','2026-12-31','D_NEW','M_B'],
  ['E1','100','B20','000010','2026-01-01','2026-12-31','D_OPS','M_C'],
  ['E2','100','A10','000010','2026-01-01','2026-12-31','D_EXT','M_D'],
  ['E1','100','A10','000030','2026-01-01','2026-12-31',null,'M_E'],
  ['E1','200','A10','000010','2026-01-01','2026-12-31','D_200','M_F'],
  ['E1','100','A10','000040','2026-08-01','2026-12-31','D_FUT','M_G'],
  ['E1','100','A10','000050','2026-01-01','2026-12-31','D_IT','M_H']
].map(([source,client,area,cc,from,to,department,manager]) =>
  ({source,client,area,cc,from,to,department,manager}));
const texts1 = [
  ['E1','100','A10','000010','vi','Dịch vụ chung'],
  ['E1','100','A10','000010','en','Shared Services'],
  ['E1','100','B20','000010','vi','Vận hành'],
  ['E2','100','A10','000010','vi','Đối tác'],
  ['E1','100','A10','000030','vi','Hỗ trợ'],
  ['E1','200','A10','000010','vi','Nhóm client 200'],
  ['E1','100','A10','000040','vi','Dự án tương lai'],
  ['E1','100','A10','000050','en','Technology']
].map(([source,client,area,cc,language,label]) =>
  ({source,client,area,cc,language,label}));
const master2 = [...master1, {
  source:'E1',client:'100',area:'A10',cc:'000020',
  from:'2026-01-01',to:'2026-12-31',department:'D_LAB',manager:'M_I'
}];
const texts2 = [...texts1, {
  source:'E1',client:'100',area:'A10',cc:'000020',
  language:'vi',label:'Phòng thí nghiệm'
}];
const keyFields = ['source','client','area','cc'];
const factFields = ['id',...keyFields,'date','amount','currency','postedDept'];
const entityKey = r => JSON.stringify(keyFields.map(k => r[k]));
const fallbackLabel = r => keyFields.map(k => r[k]).join('/');
const rawPayload = r => factFields.map(k => r[k]);
const canonical = rows => rows.map(rawPayload)
  .sort((a,b) => a[0].localeCompare(b[0]));
const contains = (r,d) => r.from <= d && d <= r.to;
function validDate(d) {
  assert.match(d,/^\d{4}-\d{2}-\d{2}$/,'DATE_FORMAT');
  const parsed = new Date(d+'T00:00:00Z');
  assert.ok(Number.isFinite(parsed.getTime()),'DATE_INVALID');
  assert.equal(parsed.toISOString().slice(0,10),d,'DATE_INVALID');
}
function requireKey(r, allowEmptyCC=false) {
  for (const k of keyFields) {
    assert.equal(typeof r[k],'string','KEY_TYPE');
    assert.equal(r[k],r[k].trim(),'KEY_WHITESPACE');
    assert.ok(r[k] !== '' || (allowEmptyCC && k === 'cc'),'KEY_EMPTY');
  }
}
function validateInput(ff,mm,tt) {
  assert.equal(new Set(ff.map(f => f.id)).size,ff.length,'FACT_DUPLICATE');
  for (const f of ff) {
    requireKey(f,true); validDate(f.date);
    assert.ok(/^F\d{2}$/.test(f.id),'FACT_ID');
    assert.ok(Number.isSafeInteger(f.amount),'AMOUNT_INTEGER');
    assert.ok(['VND','USD'].includes(f.currency),'CURRENCY');
    assert.equal(typeof f.postedDept,'string','POSTED_DEPT');
  }
  for (const m of mm) {
    requireKey(m); validDate(m.from); validDate(m.to);
    assert.ok(m.from <= m.to,'REVERSED_INTERVAL');
    assert.ok(m.department === null ||
      (typeof m.department === 'string' && m.department !== '' &&
       !m.department.startsWith('@')),'DEPARTMENT_DOMAIN');
    assert.ok(typeof m.manager === 'string' && m.manager !== '','MANAGER');
  }
  for (let i=0;i<mm.length;i++) for (let j=i+1;j<mm.length;j++) {
    if (entityKey(mm[i]) !== entityKey(mm[j])) continue;
    assert.ok(mm[i].to < mm[j].from || mm[j].to < mm[i].from,
      'OVERLAPPING_INTERVAL');
  }
  const tk = new Set();
  for (const t of tt) {
    requireKey(t);
    assert.ok(['vi','en'].includes(t.language),'TEXT_LANGUAGE');
    assert.ok(typeof t.label === 'string' && t.label.trim() !== '',
      'TEXT_EMPTY');
    const k = JSON.stringify([entityKey(t),t.language]);
    assert.ok(!tk.has(k),'DUPLICATE_TEXT_KEY'); tk.add(k);
  }
}
function resolveText(f,tt,language) {
  if (f.cc === '') return {label:'[Chưa gán mã]',textState:'NOT_APPLICABLE'};
  const all = tt.filter(t => entityKey(t) === entityKey(f));
  const selected = all.filter(t => t.language === language);
  assert.ok(selected.length <= 1,'TEXT_CARDINALITY');
  if (selected.length === 1)
    return {label:selected[0].label,textState:'EXACT'};
  return {label:fallbackLabel(f),textState:all.length > 0
    ? 'KEY_FALLBACK_LANGUAGE' : 'KEY_FALLBACK_NO_TEXT'};
}
function build(ff,mm,tt,{snapshot,mode,keyDate,language='vi'}) {
  validateInput(ff,mm,tt); validDate(keyDate);
  assert.ok(['KEY_DATE','POSTING_DATE'].includes(mode),'MODE');
  assert.ok(['vi','en'].includes(language),'LANGUAGE');
  assert.ok(typeof snapshot === 'string' && snapshot !== '','SNAPSHOT');
  return ff.map(f => {
    const lookupDate = mode === 'KEY_DATE' ? keyDate : f.date;
    const versions = mm.filter(m => entityKey(m) === entityKey(f));
    const hit = versions.filter(m => contains(m,lookupDate));
    assert.ok(hit.length <= 1,'ATTRIBUTE_CARDINALITY');
    let masterState,attributeState='NOT_APPLICABLE',department,manager=null;
    if (f.cc === '') {
      masterState='UNASSIGNED'; department='@UNASSIGNED';
    } else if (versions.length === 0) {
      masterState='MISSING_MASTER'; department='@MISSING_MASTER';
    } else if (hit.length === 0) {
      masterState='NO_VALID_INTERVAL'; department='@NO_VALID_INTERVAL';
    } else {
      masterState='VALID'; manager=hit[0].manager;
      attributeState=hit[0].department === null ? 'EMPTY' : 'PRESENT';
      department=hit[0].department ?? '@EMPTY_ATTRIBUTE';
    }
    return {...f,snapshot,mode,keyDate,lookupDate,language,
      masterState,attributeState,department,manager,...resolveText(f,tt,language)};
  });
}
function totals(rows) {
  const out = {};
  for (const r of rows) out[r.currency]=(out[r.currency]??0)+r.amount;
  return Object.fromEntries(Object.entries(out).sort());
}
function groups(rows) {
  const out = new Map();
  for (const r of rows) {
    const key = r.currency+'|'+r.department;
    const g = out.get(key) ?? {count:0,amount:0};
    g.count++; g.amount+=r.amount; out.set(key,g);
  }
  return [...out.entries()].sort(([a],[b]) => a.localeCompare(b));
}
function conserve(before,after) {
  assert.equal(after.length,before.length,'ROW_COUNT');
  assert.equal(new Set(after.map(r => r.id)).size,before.length,'ID_SET');
  assert.deepEqual(canonical(after),canonical(before),'FACT_PAYLOAD');
  assert.deepEqual(totals(after),totals(before),'CURRENCY_TOTAL');
}
const ctx = {snapshot:'LAB-MD-01',mode:'KEY_DATE',keyDate:'2026-07-01'};
const r1 = build(facts,master1,texts1,ctx);
const expectedMap = [
  ['F01','VALID','PRESENT','D_NEW','EXACT'],
  ['F02','VALID','PRESENT','D_NEW','EXACT'],
  ['F03','VALID','PRESENT','D_NEW','EXACT'],
  ['F04','VALID','PRESENT','D_OPS','EXACT'],
  ['F05','VALID','PRESENT','D_EXT','EXACT'],
  ['F06','MISSING_MASTER','NOT_APPLICABLE','@MISSING_MASTER','KEY_FALLBACK_NO_TEXT'],
  ['F07','UNASSIGNED','NOT_APPLICABLE','@UNASSIGNED','NOT_APPLICABLE'],
  ['F08','VALID','EMPTY','@EMPTY_ATTRIBUTE','EXACT'],
  ['F09','VALID','PRESENT','D_NEW','EXACT'],
  ['F10','VALID','PRESENT','D_200','EXACT'],
  ['F11','NO_VALID_INTERVAL','NOT_APPLICABLE','@NO_VALID_INTERVAL','EXACT'],
  ['F12','VALID','PRESENT','D_IT','KEY_FALLBACK_LANGUAGE']
];
const mapping = rows => rows.map(r =>
  [r.id,r.masterState,r.attributeState,r.department,r.textState]);
conserve(facts,r1);
assert.deepEqual(mapping(r1),expectedMap,'EXPLICIT_MAPPING');
assert.deepEqual(totals(r1),{USD:900,VND:56500},'EXPECTED_TOTALS');
const expectedGroups = [
  ['USD|D_NEW',{count:1,amount:900}],
  ['VND|@EMPTY_ATTRIBUTE',{count:1,amount:0}],
  ['VND|@MISSING_MASTER',{count:1,amount:5000}],
  ['VND|@NO_VALID_INTERVAL',{count:1,amount:2000}],
  ['VND|@UNASSIGNED',{count:1,amount:4000}],
  ['VND|D_200',{count:1,amount:6000}],
  ['VND|D_EXT',{count:1,amount:3000}],
  ['VND|D_IT',{count:1,amount:1500}],
  ['VND|D_NEW',{count:3,amount:28000}],
  ['VND|D_OPS',{count:1,amount:7000}]
].sort(([a],[b]) => a.localeCompare(b));
assert.deepEqual(groups(r1),expectedGroups,'EXPECTED_GROUPS');
const byId = (rows,id) => rows.find(r => r.id === id);
assert.equal(byId(r1,'F11').label,'Dự án tương lai');
assert.equal(byId(r1,'F12').label,'E1/100/A10/000050');
assert.equal(byId(r1,'F01').manager,'M_B');
const rp = build(facts,master1,texts1,{...ctx,mode:'POSTING_DATE'});
conserve(facts,rp);
const expectedPosting = expectedMap.map(x => [...x]);
expectedPosting[0][3]='D_OLD';
assert.deepEqual(mapping(rp),expectedPosting,'POSTING_MAPPING');
assert.equal(groups(rp).find(([k]) => k === 'VND|D_OLD')[1].amount,10000);
assert.equal(groups(rp).find(([k]) => k === 'VND|D_NEW')[1].amount,18000);
const june = build(facts,master1,texts1,{...ctx,keyDate:'2026-06-30'});
for (const id of ['F01','F02','F03','F09'])
  assert.equal(byId(june,id).department,'D_OLD','JUNE_BOUNDARY');
const august = build(facts,master1,texts1,{...ctx,keyDate:'2026-08-01'});
assert.equal(byId(august,'F11').department,'D_FUT','AUGUST_BOUNDARY');
const r2 = build(facts,master2,texts2,{...ctx,snapshot:'LAB-MD-02'});
conserve(facts,r2);
const expectedMap2 = expectedMap.map(x => [...x]);
expectedMap2[5]=['F06','VALID','PRESENT','D_LAB','EXACT'];
assert.deepEqual(mapping(r2),expectedMap2,'LATE_MASTER_MAPPING');
assert.equal(byId(r2,'F06').label,'Phòng thí nghiệm');
assert.deepEqual(r2.filter((r,i) =>
  r.department !== r1[i].department).map(r => r.id),['F06']);
const badVnd = rows => rows.filter(r => r.currency === 'VND' &&
  r.attributeState !== 'PRESENT').reduce((s,r) => s+r.amount,0);
assert.equal(badVnd(r1),11000); assert.equal(badVnd(r2),6000);
const scope = facts.filter(f =>
  f.source === 'E1' && f.client === '100' && f.area === 'A10');
const scoped = build(scope,master1,texts1,ctx);
conserve(scope,scoped);
assert.equal(scoped.length,9);
assert.deepEqual(totals(scoped),{USD:900,VND:40500});
const badCases = [];
function detected(name,fn,pattern) {
  assert.throws(fn,pattern); badCases.push(name);
}
// Một khóa có hai phiên bản hiệu lực: không chọn first/last.
detected('overlap',() => build(facts,[...master1,{
  ...master1[0],from:'2026-06-30',to:'2026-07-15'
}],texts1,ctx),/OVERLAPPING_INTERVAL/);
detected('duplicate_text',() => build(facts,master1,
  [...texts1,{...texts1[0],label:'Tên khác'}],ctx),/DUPLICATE_TEXT_KEY/);
detected('numeric_key',() => build(facts.map(f => f.id === 'F01'
  ? {...f,cc:10} : f),master1,texts1,ctx),/KEY_TYPE/);
// Sai compounding: tổng và số dòng vẫn đúng, mapping sai.
const wrongKey = r1.map(r => {
  const m = master1.find(m => m.cc === r.cc && contains(m,ctx.keyDate));
  return m && m.department !== null ? {...r,department:m.department} : {...r};
});
conserve(facts,wrongKey);
detected('cc_only_mapping',() => assert.deepEqual(mapping(wrongKey),
  expectedMap),/Expected values/);
// Text nhiều ngôn ngữ bị nhân bản khi không chọn language.
const fanout = r1.flatMap(r => {
  const tx = texts1.filter(t => entityKey(t) === entityKey(r));
  return tx.length ? tx.map(t => ({...r,label:t.label})) : [{...r}];
});
assert.equal(fanout.length,16);
assert.deepEqual(totals(fanout),{USD:1800,VND:84500});
detected('language_fanout',() => conserve(facts,fanout),/ROW_COUNT/);
const inner = r1.filter(r => r.masterState === 'VALID');
assert.equal(inner.length,9);
assert.deepEqual(totals(inner),{USD:900,VND:45500});
detected('inner_loses_facts',() => conserve(facts,inner),/ROW_COUNT/);
const noZero = r1.filter(r => r.amount !== 0);
assert.deepEqual(totals(noZero),totals(r1));
detected('zero_row_lost',() => conserve(facts,noZero),/ROW_COUNT/);
const changedPayload = r1.map(r => ({...r,amount:r.amount+
  (r.id === 'F01' ? 100 : r.id === 'F02' ? -100 : 0)}));
assert.deepEqual(totals(changedPayload),totals(r1));
assert.deepEqual(groups(changedPayload),groups(r1));
detected('compensating_payload',() => conserve(facts,changedPayload),
  /FACT_PAYLOAD/);
assert.equal(badCases.length,8);
console.log(JSON.stringify({result:'PASS',fixture:'SYNTHETIC_ONLY',
  facts:facts.length,masterVersions:[master1.length,master2.length],
  textRows:[texts1.length,texts2.length],totals:totals(r1),
  unclassifiedVND:[badVnd(r1),badVnd(r2)],
  changedAfterLateMaster:['F06'],negativeCasesDetected:badCases.length,
  scopeRows:scoped.length,scopeTotals:totals(scoped)},null,2));
```

### 11.2. Kết quả đối chiếu mong đợi

```json
{
  "result": "PASS",
  "fixture": "SYNTHETIC_ONLY",
  "facts": 12,
  "masterVersions": [8, 9],
  "textRows": [8, 9],
  "totals": {"USD": 900, "VND": 56500},
  "unclassifiedVND": [11000, 6000],
  "changedAfterLateMaster": ["F06"],
  "negativeCasesDetected": 8,
  "scopeRows": 9,
  "scopeTotals": {"USD": 900, "VND": 40500}
}
```

`negativeCasesDetected = 8` nghĩa là tám biến thể cố tình sai đã bị bộ assert phát hiện theo kỳ vọng; không phải tám lỗi còn tồn tại trong fixture hợp lệ. Hai bộ tổng, mapping tường minh và kiểm tra biên được đánh giá độc lập với các biến thể đó.

Nếu mã dừng ở một assert, hãy đọc tên điều kiện, giữ nguyên dữ liệu đầu vào và đối chiếu bảng kỳ vọng. Đừng xóa assert để có chữ PASS. Một thay đổi hợp đồng có chủ đích phải đi cùng giải thích và đáp án mới tính tay; không cập nhật expected theo kết quả đang sai.

### 11.3. Những điều bộ kiểm tra cố ý không làm

- Không kiểm tra request hay trạng thái kích hoạt trong BW; snapshot chỉ là mảng dữ liệu bất biến đã khai báo.
- Không xác định InfoObject chuẩn nào tương ứng với trường minh họa; không suy tên DataSource/CDS view.
- Không diễn giải conversion exit, SID, phân quyền, cache hoặc lịch chạy process chain.
- Không chứng minh khả năng mở rộng hiệu năng; phép duyệt mảng đơn giản ưu tiên dễ đọc, không phải thiết kế xử lý dữ liệu lớn.
- Không khẳng định mọi ngày và mọi mã ngoài fixture đều được hỗ trợ; hàm kiểm tra yêu cầu ngày hợp lệ và đầu vào theo hợp đồng này.
- Không chuyển VND sang USD hoặc ngược lại; không làm tròn hay tính tỷ giá.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Kiểm tra nào bắt được? | Nguyên nhân được minh họa | Hướng xử lý ở mức chuẩn bị |
|---|---|---|---|
| F04, F05, F10 nhận `D_NEW`, tổng vẫn khớp | Mapping theo ID và khóa đầy đủ | Chỉ tra `cc` | Sửa hợp đồng khóa, đối chiếu namespace ở hai phía |
| Tăng lên 16 dòng, VND 84500, USD 1800 | Số dòng, ID, tổng tiền tệ | Ghép mọi text mà không chọn ngôn ngữ | Khẳng định tối đa một text cho khóa và ngôn ngữ đã chọn |
| Còn 9 dòng và VND 45500 | Bảo toàn tập fact | Inner join loại F06, F07, F11 | Giữ ngoại lệ hoặc chặn xuất bản rõ ràng; không giấu sự thiếu hụt |
| Tổng vẫn đúng nhưng F08 biến mất | Kiểm tra số dòng và ID | Loại dòng amount bằng không | Giữ chi tiết; quyết định zero suppression chỉ ở lớp hiển thị phù hợp |
| Tổng từng nhóm không đổi nhưng payload sai | So toàn bộ trường gốc theo ID | Hai amount bù trừ +100/-100 | Không chỉ nghiệm thu bằng tổng hoặc biểu đồ |
| Gọi F01 đổi nhóm là mất tiền, rồi sửa ngày fact | So ngữ cảnh mode và lookupDate | Bỏ qua hai câu hỏi thời gian khác nhau làm sai chứng từ gốc | Giữ fact, giải thích KEY_DATE so với POSTING_DATE và kiểm tra tổng bất biến |
| Nạp thêm F06 vì nó đổi nhóm ở lần sau | So snapshot và danh sách ID đổi | Nhầm master đến muộn với giao dịch mới gây cộng tiền hai lần | Giữ bằng chứng trước/sau, chỉ enrichment lại cùng 12 ID |
| Coi F11 hợp lệ vì đã hiện tên | Hai trục master/text riêng | Text không chứng minh phủ hiệu lực, dẫn tới nhóm tùy tiện | Giữ NO_VALID_INTERVAL, yêu cầu xác nhận khoảng hiệu lực từ chủ dữ liệu |
| Đổi khóa hoặc nhóm của F12 để có tên tiếng Việt | TextState và language | Chữa thiếu bản dịch ở lớp định danh làm sai đối tượng | Giữ D_IT và khóa đầy đủ, bổ sung text vi đúng khóa nếu được phép |
| Một ngày khớp hai phiên bản | Kiểm tra chồng khoảng | Hiệu lực mâu thuẫn | Từ chối bộ master, không chọn bản đầu/cuối theo thứ tự file |

Đừng sửa sai lệch ở lớp không gây ra nó. Thay text của F04 không chữa được join thiếu controlling area. Nạp lại fact không chữa được việc query đang dùng ngày khóa khác. Bật navigation attribute cũng không tự sửa bộ master bị chồng khoảng.

Một nguyên tắc hữu ích: trước khi đụng vào dữ liệu, chỉ ra **dòng nào, thuộc tính nào, theo ngày nào, trong snapshot nào** đang khác kỳ vọng. Nếu không chỉ được bốn điều này, cuộc thảo luận rất dễ biến thành “báo cáo sai” mà không có giả thuyết kiểm chứng được.

## 12. Dữ liệu chủ đến muộn và sửa hồi tố

### 12.1. Một trình tự xử lý trên giấy

Với F06 trong LAB-MD-01:

1. Giữ nguyên fact gốc, kể cả khóa đầy đủ và amount 5000 VND.
2. Ghi `MISSING_MASTER`; tách số tiền ra nhóm kỹ thuật chứ không gán đại cho `D_NEW`.
3. Xác nhận vấn đề là thiếu đối tượng trong bộ tham chiếu, không phải thiếu riêng text hoặc thiếu khoảng hiệu lực.
4. Khi có LAB-MD-02 đã được kiểm chứng, chạy lại enrichment trên **cùng tập fact**, cùng ngày khóa và ngôn ngữ.
5. So theo ID: chỉ F06 được đổi quan hệ; amount, currency, date và định danh gốc không đổi.
6. Ghi sự dịch chuyển 5000 từ `@MISSING_MASTER` sang `D_LAB`, không ghi doanh thu/chi phí mới.

Bài không ấn định trình tự nạp chuẩn áp dụng cho mọi ADSO hoặc loại kiểm tra dữ liệu chủ của BW. Trong dự án, kiểm tra khóa/master khi nạp, cách tạo SID và điều kiện sử dụng dữ liệu phải căn cứ thiết kế cùng phiên bản đang vận hành. Không lấy quy tắc giữ dòng của JavaScript làm bằng chứng hệ thống thật sẽ tự chấp nhận mọi fact thiếu master.

### 12.2. Sửa hồi tố không phải đổi ngày fact

Giả sử chủ dữ liệu xác nhận từ 01-07 trung tâm `000010` thực ra phải thuộc `D_CORRECT`, thay cho `D_NEW`. Đây là một tình huống giả định mở rộng để thảo luận, **không có trong fixture hoặc oracle**. Nếu cập nhật snapshot mới, cần nêu rõ:

- Thay đổi hiệu lực của quan hệ master, không đổi ngày chứng từ để ép kết quả.
- Những báo cáo tái dựng lịch sử có thể đổi; những trường phân loại nguyên trạng đã lưu trên fact vẫn giữ nguyên nếu hợp đồng yêu cầu vậy.
- Báo cáo cũ sử dụng snapshot nào cần được biết để tái lập; ghi đè mà không lưu bằng chứng có thể khiến không giải thích được lần đối chiếu trước.
- Khi phát hành lại số liệu, cần diễn giải phần chuyển nhóm và phần tổng bất biến theo từng tiền tệ.

Không tự suy rằng quan hệ “mới nhất” luôn có giá trị cho toàn bộ quá khứ. Cũng không tự suy rằng mọi sai sót quá khứ đều phải đóng băng mãi. Quyết định thuộc yêu cầu nghiệp vụ về cách nhìn và việc sửa sai, cần được ghi trong hợp đồng báo cáo.

## 13. Text, ngôn ngữ và trình bày không làm thay đổi quyền dữ liệu

Một báo cáo dễ đọc nên cho phép nhận ra cả mã và tên. Nhưng tên có thể trùng, đổi hoặc thiếu bản dịch. Vì vậy, khi nghiệm thu hãy dùng khóa đầy đủ; khi trình bày có thể chọn key/text theo nhu cầu người dùng mà không làm mất dấu vết.

Trong fixture, text `Dịch vụ chung` không chứa hiệu lực thuộc tính. Nó vẫn như cũ ở cả hai phiên bản `D_OLD`, `D_NEW`. Nếu dùng tên đó làm nhãn một dòng tổng, người đọc vẫn cần biết ngày khóa đã chọn và bộ master đang dùng. Một tooltip không bù được việc phần đầu báo cáo hoàn toàn giấu chính sách thời gian.

Báo cáo học tập có thể hiển thị ngữ cảnh như sau:

```text
Cách nhìn: theo ngày khóa chung 2026-07-01
Dữ liệu tham chiếu: LAB-MD-01
Ngôn ngữ mong muốn: vi; thiếu text thì hiện khóa, không tự đổi ngôn ngữ
Phạm vi ví dụ: toàn bộ fixture tổng hợp
Ngoại lệ VND: 4 dòng, 11000 VND chưa có nhóm đơn vị hợp lệ
Tiền tệ: hiển thị riêng; không quy đổi
```

Đừng dùng bộ lọc mặc định để giả làm phân quyền. Cột manager và text cũng có thể chứa thông tin cần hạn chế trong dự án thật; ẩn một cột khỏi biểu đồ không có nghĩa người dùng không thể truy cập nó ở tầng khác. Phạm vi được phép phải được kiểm tra bằng cơ chế bảo mật thật, trong nhiệm vụ kiểm chứng riêng.

Ca `scope` trong oracle chỉ lấy E1/100/A10 để tính trước subset. Kết quả là 9 dòng, 40500 VND, 900 USD. Nó chứng minh phép tính của tập con tự tạo, không chứng minh người dùng thật chỉ đọc được tập con đó, không chứng minh cả text và master đã được bảo vệ. Không chia sẻ fixture thật hoặc log chứa tên người phụ trách chỉ vì một kiểm tra tổng tiền đã PASS.

## 14. Quy trình thực hành không cần kết nối SAP

### Bước A. Chốt câu hỏi

Ghi rõ đang muốn nguyên trạng theo chứng từ, tái dựng theo ngày chứng từ hay tái trình bày theo ngày khóa chung. Điền ngày, ngôn ngữ, snapshot và phạm vi. Tránh các từ mơ hồ như “mới nhất”, “đúng thời điểm” nếu không kèm định nghĩa.

### Bước B. Khóa và grain

Viết khóa đầy đủ bằng ví dụ có xung đột thật trong fixture: F02 và F04 cùng `cc` nhưng khác `area`; F02 và F05 khác source; F02 và F10 khác client. Giữ các trường định danh nguyên dạng và chỉ rõ `id` là khóa học tập.

### Bước C. Kiểm tra dữ liệu chủ trước enrichment

Kiểm tra kiểu khóa, khoảng bị đảo, khoảng chồng, đơn vị có prefix kỹ thuật bị cấm và text trùng khóa-ngôn ngữ. Không giải quyết mâu thuẫn bằng việc sort rồi lấy một dòng. Khoảng trống tại ngày cần báo cáo phải được đếm như ngoại lệ có tác động.

### Bước D. Enrichment có kiểm soát

Mỗi fact tạo đúng một kết quả học tập. Thuộc tính và text được chọn riêng theo hợp đồng. Trạng thái thiếu phải có nguyên nhân; fact gốc không bị thay nội dung bởi kết quả master.

### Bước E. Đối chiếu nhiều lớp

Thực hiện cả bốn lớp:

1. Tập ID và số dòng.
2. Payload gốc theo ID, không chỉ amount.
3. Tổng và số dòng theo tiền tệ, nhóm, trạng thái.
4. Mapping tường minh cho các dòng biên hoặc xung đột định danh.

Các lớp không thay nhau. Tổng khớp không bỏ qua được lớp 2; mapping đúng vài ví dụ không bỏ qua được lớp 1.

### Bước F. Diễn giải thay đổi

Đổi mode hoặc snapshot có chủ ý, giữ phần còn lại cố định và chỉ ra ID bị ảnh hưởng. Với fixture: đổi KEY_DATE sang POSTING_DATE làm F01 đổi nhóm; đổi LAB-MD-01 sang LAB-MD-02 ở KEY_DATE 01-07 làm F06 đổi nhóm. Nếu nhiều ID hơn kỳ vọng bị đổi, cần điều tra thay vì giải thích chung là “master đã cập nhật”.

### Bước G. Bàn giao hạn chế

Viết rõ bài kiểm chứng chỉ là ngoại tuyến. Liệt kê phần chưa được chứng minh: trạng thái nạp/kích hoạt thật, mô hình InfoProvider, query, phân quyền, hiệu năng và khả năng người dùng truy cập báo cáo. Không dùng chữ “đã triển khai” hoặc “đã chạy SAP thành công” cho kết quả mảng JavaScript.

## 15. Sản phẩm mẫu: hồ sơ bàn giao dữ liệu chủ cho báo cáo chi phí

### Kịch bản và đầu vào

Nhóm kiểm soát chi phí giả lập cần một bản phân bổ theo cơ cấu ngày 01-07-2026, không phải cơ cấu riêng tại ngày chứng từ. Đầu vào là nguyên vẹn 12 fact ở phần 9.2, 8 phiên bản master và 8 text của LAB-MD-01. Sau đó nhóm nhận LAB-MD-02 với đúng một attribute và một text bổ sung cho 000020; không nhận thêm fact. Không dùng tình huống D_CORRECT thảo luận ở phần 12.2 để thay fixture này.

Mục tiêu của bàn giao là cho người khác tái lập được mapping, nhận ra ngoại lệ và phân biệt chuyển nhóm với giao dịch mới. Nhóm không được kết luận báo cáo đủ điều kiện phát hành trên SAP chỉ từ kết quả offline.

### Hồ sơ hoàn chỉnh của fixture

```text
Hồ sơ: LAB-COST-MASTER-READY-01; loại: bài học tổng hợp ngoại tuyến.
Chủ sở hữu câu hỏi giả lập: nhóm kiểm soát chi phí.
Chủ dữ liệu giả lập: data steward phụ trách master và text.
Đầu vào giao dịch: F01–F12, nguyên payload, 12 ID duy nhất.
Khóa đối tượng: [source, client, area, cc], giữ kiểu chuỗi/số không đầu.
Đích phân tích: department để nhóm/lọc; manager chỉ để hiển thị.
Mode: KEY_DATE; ngày khóa: 2026-07-01; scope: toàn bộ fixture.
Ngôn ngữ: vi; thiếu text thì hiện khóa, không tự đổi sang en.
Hiệu lực: from <= ngày tra <= to; nhiều phiên bản khớp thì từ chối.

Lần A / LAB-MD-01: 8 phiên bản thuộc tính, 8 text.
Đầu ra: 12 dòng, đủ 12 ID, không khác payload fact.
Tổng tách riêng: 56500 VND và 900 USD.
Nhóm VND hợp lệ: D_NEW=28000; D_OPS=7000; D_EXT=3000;
                 D_200=6000; D_IT=1500.
Ngoại lệ VND: MISSING_MASTER F06=5000; UNASSIGNED F07=4000;
             EMPTY_ATTRIBUTE F08=0; NO_VALID_INTERVAL F11=2000.
Tổng chưa có nhóm đơn vị hợp lệ: 4 dòng, 11000 VND.
Nhóm USD: D_NEW=900, 1 dòng F09; không quy đổi.
Text: F11 có vi dù thiếu hiệu lực; F12 hiện E1/100/A10/000050.

Lần B / LAB-MD-02: 9 phiên bản thuộc tính, 9 text; cùng 12 fact.
Chỉ F06 đổi: @MISSING_MASTER -> D_LAB; amount=5000 VND giữ nguyên.
F06 nhận text Phòng thí nghiệm, master VALID, attribute PRESENT.
Tổng chưa có nhóm hợp lệ: 3 dòng, 6000 VND; F07/F08/F11 còn mở.
ID, payload và tổng từng tiền tệ không đổi; không append giao dịch.

Đối chứng thời gian riêng: POSTING_DATE trên LAB-MD-01 chỉ đổi F01;
VND D_OLD=10000 và D_NEW=18000, tổng vẫn 56500 VND/900 USD.
Đối chứng chất lượng: 8 biến thể sai trong oracle bị phát hiện.
Kết luận: hợp đồng/mapping/đối soát của fixture đạt các kiểm tra đã nêu;
         ngoại lệ được giữ rõ, chưa phải chấp thuận phát hành hệ thống.
Chưa xác nhận: load/activation, InfoProvider/query, Analysis Authorization,
               hiệu năng, giao diện tiêu thụ hoặc bất kỳ runtime SAP nào.
```

Chi tiết mười nhóm ở phần 10.2 và mapping đủ F01–F12 là phụ lục của hồ sơ, không được thay bằng một ảnh tổng tiền. Một hồ sơ bàn giao thật phải có bằng chứng và chủ sở hữu được xác minh; các vai trò trên chỉ là tên vai trò giả lập, không gán nhiệm vụ cho người thật.

### Vì sao chọn thiết kế này?

1. **Giữ namespace thay vì chỉ giữ cc:** bốn đối tượng mã 000010 ở nguồn/client/area khác nhau phải ra D_NEW, D_OPS, D_EXT, D_200. Tổng vẫn khớp khi ghép sai nên cần mapping theo ID.
2. **Đóng ngữ cảnh thời gian và snapshot:** KEY_DATE trả lời đúng yêu cầu cơ cấu chung. Tách mode và snapshot giúp nhận ra F01 đổi do đổi câu hỏi, F06 đổi do dữ liệu tham chiếu được bổ sung.
3. **Tách trạng thái master, attribute và text:** F11 cho thấy có tên không đủ để kết luận hợp lệ; F12 cho thấy thiếu bản dịch không làm mất D_IT. Trạng thái riêng chỉ đúng lớp cần xử lý.
4. **Bảo toàn fact trước khi cộng nhóm:** F08 bằng không và hai sai lệch bù trừ có thể lọt qua tổng. So ID/payload giữ được bằng chứng không mất, nhân hoặc sửa chứng từ.
5. **Bàn giao có ngoại lệ thay vì giả nhận sạch:** 11000 rồi 6000 VND chưa phân loại được nêu cùng số dòng. Kết quả này chỉ cho phép thảo luận chất lượng fixture, không thay quyền hoặc quyết định phát hành thật.

### Tiêu chí nghiệm thu và nhánh ngoại lệ

| # | Given | When | Then |
|---|---|---|---|
| 1 | Đủ 12 fact và LAB-MD-01, KEY_DATE 01-07, vi | Lập kết quả enrichment | Đủ 12 ID, payload không đổi, tổng 56500 VND/900 USD, mapping khớp phần 10.2 |
| 2 | Cùng cc 000010 ở bốn namespace | Phân nhóm theo ngày khóa | F02/F04/F05/F10 lần lượt D_NEW/D_OPS/D_EXT/D_200, không gộp danh tính |
| 3 | F06/F07/F08/F11 chưa có nhóm hợp lệ | Tổng hợp ngoại lệ lần A | Giữ đủ 4 dòng với 11000 VND, tách nguyên nhân; không tự phân bổ sang đơn vị thật |
| 4 | Cùng fact/ngày/ngôn ngữ, thay bằng LAB-MD-02 | So lần B với lần A | Chỉ F06 đổi nhóm/text/trạng thái liên quan, tiền chưa phân loại còn 6000 VND; tiền và payload gốc bất biến |
| 5 | Master có hai khoảng cùng chứa 30-06 hoặc 01-07 | Kiểm tra đầu vào | Từ chối bộ tham chiếu bằng OVERLAPPING_INTERVAL, không tạo kết luận một-phần đạt |
| 6 | F12 chỉ có text en, F11 có text vi nhưng thiếu hiệu lực | Trình bày chi tiết | F12 giữ D_IT/khóa fallback; F11 giữ NO_VALID_INTERVAL, không lấy tên để chứng nhận master |

**Nhánh thiếu dữ liệu:** giữ F06/F07/F08/F11 theo đúng trạng thái và bàn giao tác động; không mở quyền sửa dữ liệu thật. **Nhánh mâu thuẫn dữ liệu:** chồng hiệu lực hoặc trùng text theo cùng ngôn ngữ làm dừng build; data steward giả lập phải đưa bộ tham chiếu nhất quán mới để tiếp tục bài học. Khi chỉ đổi mode sang POSTING_DATE, lập đối chứng riêng, không cộng nó vào lần A hoặc B.

### Mẫu để tự dùng lại

Có thể điền mẫu sau cho một câu hỏi khác được giao. Đây là mẫu nội dung, không yêu cầu tạo tệp hoặc gửi dữ liệu đi đâu.

```text
Câu hỏi báo cáo:
Grain fact và khóa định danh:
Khóa đối tượng master đầy đủ:
Thuộc tính để hiển thị / để phân nhóm:
Mode và ngày dùng để tra:
Snapshot dữ liệu chủ:
Ngôn ngữ và chính sách text thiếu:

Số fact trước / sau:
ID thiếu / dư / trùng:
Payload fact khác biệt:
Tổng theo từng tiền tệ trước / sau:
Mapping các dòng F01, F04, F05, F06, F07, F08, F10, F11, F12:
Ngoại lệ và tác động theo tiền tệ:
ID đổi nhóm khi thay snapshot hoặc mode:

Kết luận đúng phạm vi:
Phần chưa kiểm chứng trên SAP:
```

Một bản ghi tốt giải thích PASS đối với fixture, ngày, snapshot và hợp đồng nào. Nếu còn master thiếu hoặc khoảng hiệu lực trống, ghi rõ tác động thay vì gọi cả bộ dữ liệu sạch vì tổng tiền khớp.

## Bài thực hành

Các bài dưới đây độc lập trong cách đặt câu hỏi. Không tự cộng các tình huống lỗi với nhau thành một bộ dữ liệu khác, trừ khi đề yêu cầu.

### Bài 1. Cùng mã, khác đối tượng

Một người đề xuất bỏ `source`, `client`, `area` khỏi khóa vì tất cả đều là trung tâm chi phí `000010`. Hãy dùng F02, F04, F05 và F10 để chứng minh đề xuất đó làm mất thông tin gì. Vì sao tổng 56500 VND vẫn có thể đúng sau lỗi này?

**Đầu vào:** bốn fact đã nêu và LAB-MD-01 tại KEY_DATE 01-07. **Đầu ra:** bảng bốn khóa đầy đủ/đơn vị đúng, kèm một đoạn giải thích vì sao tổng tiền không phát hiện đủ lỗi.

### Bài 2. Chốt ngày và phân bổ

Tính riêng nhóm D_OLD, D_NEW theo VND ở LAB-MD-01 cho hai cách nhìn KEY_DATE 01-07 và POSTING_DATE. Dòng nào đổi nhóm? Có được đổi date hoặc postedDept của dòng đó để hai kết quả giống nhau không?

**Đầu vào:** nguyên 12 fact và LAB-MD-01, chỉ thay mode; giữ keyDate 01-07 và language vi. **Đầu ra:** bảng hai mode với D_OLD/D_NEW và tổng riêng VND/USD, danh sách ID đổi nhóm, quyết định về payload gốc.

### Bài 3. Phân biệt bốn ngoại lệ

Giải thích từng trường hợp F06, F07, F08, F11 ở ngày khóa 01-07 trong snapshot đầu. Với mỗi dòng, ghi: có mã không, có đối tượng master không, có khoảng hiệu lực không, thuộc tính có giá trị không, tiền tệ và amount bị tác động.

**Đầu vào:** bốn fact và cả master/text của LAB-MD-01. **Đầu ra:** bảng bốn dòng với trạng thái master/attribute/text, cách xử lý và tổng chưa có nhóm hợp lệ; dùng “không áp dụng” khi chưa thể xét thuộc tính.

### Bài 4. Text làm nhân tiền

Giả sử mỗi kết quả được nối với toàn bộ text cùng khóa mà không chọn ngôn ngữ. Những ID nào bị nhân? Tính số dòng và tổng theo VND/USD. Vì sao thêm `DISTINCT label` hoặc chỉ đổi thứ tự sort không phải cách sửa đúng?

**Đầu vào:** kết quả KEY_DATE 01-07 của 12 fact và toàn bộ texts1, giữ dòng chưa có text. **Đầu ra:** danh sách ID bị nhân, số dòng/tổng sai, một quy tắc cardinality đúng thay cho DISTINCT hoặc sort.

### Bài 5. Master đến muộn

So LAB-MD-01 và LAB-MD-02 với cùng KEY_DATE 01-07. Lập bản ghi thay đổi chỉ gồm ID, nhóm cũ, nhóm mới, amount, currency. Tổng chưa có đơn vị hợp lệ giảm bao nhiêu? Nêu hai điều phải không đổi.

**Đầu vào:** cùng 12 fact, hai snapshot ở phần 9; chỉ thay bộ tham chiếu. **Đầu ra:** bản ghi chuyển nhóm, bảng ngoại lệ trước/sau và ít nhất hai bất biến có giá trị kiểm chứng cụ thể.

### Bài 6. Kiểm tra mạnh hơn tổng

Một báo cáo bỏ F08. Báo cáo khác tăng amount F01 thêm 100 và giảm F02 đi 100. Cả hai vẫn khớp tổng VND; báo cáo thứ hai còn khớp tổng từng nhóm. Chọn lớp kiểm tra để phát hiện từng lỗi, giải thích vì sao không nên chỉ dùng biểu đồ tổng.

**Đầu vào:** hai biến thể độc lập trên r1, không kết hợp hai lỗi. **Đầu ra:** bảng biến thể/chỉ số còn khớp/kiểm tra phải FAIL/giải thích, giữ nguyên expected tính trước.

### Bài 7. Khoảng hiệu lực mâu thuẫn

Thêm một phiên bản cho E1/100/A10/000010 từ 30-06 đến 15-07 với đơn vị mới. Có nên chọn bản có `from` lớn nhất để tiếp tục báo cáo không? Chỉ ra ngày giao ranh nào trong dữ liệu đã đủ làm hai bản cùng khớp.

**Đầu vào:** master1 cộng một bản from 2026-06-30/to 2026-07-15, các trường còn lại hợp lệ. **Đầu ra:** ít nhất hai ngày và cặp phiên bản xung đột, quyết định dừng hoặc tiếp tục cùng lý do; không cần sửa master thật.

### Bài 8. Hạn chế kết luận

Sau khi oracle trả PASS, một đồng nghiệp viết “Master data đã active trên SAP và user đã được phân quyền theo controlling area”. Hãy sửa câu kết luận sao cho đúng bằng chứng đang có và nêu ít nhất ba phần cần kiểm chứng riêng trước khi có thể kết luận về hệ thống thật.

**Đầu vào:** chỉ kết quả oracle ngoại tuyến và câu kết luận trên, không có bằng chứng SAP. **Đầu ra:** một câu kết luận thay thế và danh sách ít nhất ba nhóm bằng chứng còn thiếu, không thử kết nối hoặc phân quyền thật.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án và lập luận</summary>

**Bài 1.** Bốn khóa đầy đủ khác nhau: E1/100/A10/000010, E1/100/B20/000010, E2/100/A10/000010, E1/200/A10/000010. Đơn vị kỳ vọng tương ứng ở ngày khóa 01-07 là D_NEW, D_OPS, D_EXT, D_200. Chọn bản đầu theo `cc` gán sai quan hệ nhưng không nhất thiết nhân hoặc mất fact; vì amount vẫn giữ, tổng tiền tệ vẫn có thể khớp. Cần mapping theo ID/khóa, không chỉ tổng.

**Bài 2.** KEY_DATE 01-07 có VND D_NEW 28000, không có nhóm D_OLD trong kết quả fixture. POSTING_DATE có D_OLD 10000 và D_NEW 18000. Cả hai mode vẫn có tổng 56500 VND và 900 USD riêng biệt. F01 là dòng đổi nhóm; USD D_NEW vẫn 900. Không sửa date, postedDept hoặc amount để ép hai cách nhìn giống nhau. Đây là hai câu hỏi phân loại khác nhau, phải thể hiện mode và ngày trong ngữ cảnh.

**Bài 3.** F06 có mã 000020 nhưng chưa có master, amount 5000 VND. F07 không gán mã, amount 4000 VND; không được gọi nó là đối tượng hợp lệ chưa dịch tên. F08 có master hiệu lực nhưng department null, amount 0 VND, vẫn phải giữ dòng. F11 có đối tượng và text nhưng khoảng đầu tiên bắt đầu 01-08; ngày khóa 01-07 chưa có phiên bản, amount 2000 VND. Bốn dòng đóng góp 11000 VND chưa có nhóm hợp lệ trong fixture.

| ID | Có mã / đối tượng master / khoảng hiệu lực tại ngày tra | masterState / attributeState | textState | Cách xử lý |
|---|---|---|---|---|
| F06 | Có / không / không áp dụng | MISSING_MASTER / NOT_APPLICABLE | KEY_FALLBACK_NO_TEXT | Giữ 5000 VND ở nhóm thiếu master, hiện khóa |
| F07 | Không / không áp dụng / không áp dụng | UNASSIGNED / NOT_APPLICABLE | NOT_APPLICABLE | Giữ 4000 VND ở nhóm chưa gán mã |
| F08 | Có / có / có | VALID / EMPTY | EXACT | Giữ dòng 0 VND, báo thuộc tính rỗng |
| F11 | Có / có / không | NO_VALID_INTERVAL / NOT_APPLICABLE | EXACT | Giữ 2000 VND ở nhóm thiếu hiệu lực dù đã có tên |

**Bài 4.** F01, F02, F03 và F09 đều thuộc E1/100/A10/000010, có hai text vi/en nên mỗi dòng xuất hiện hai lần. Thêm bốn dòng, tổng thành 16; phần VND bị cộng thêm 28000 thành 84500, USD thêm 900 thành 1800. Hai label khác nhau nên DISTINCT label không xóa được bản sao nghiệp vụ. Chọn ngôn ngữ theo hợp đồng và bảo đảm cardinality mới đúng; không chọn ngẫu nhiên theo sort.

**Bài 5.** Chỉ F06: @MISSING_MASTER → D_LAB, 5000 VND. Chưa phân loại giảm từ 11000 xuống 6000 VND, giảm 5000. Tập 12 ID và toàn bộ payload fact phải không đổi; tổng tiền tệ vẫn 56500 VND, 900 USD. Text và trạng thái được giải thích tốt hơn chứ không có giao dịch mới.

**Bài 6.** Bỏ F08 bị số dòng và tập ID phát hiện dù amount bằng không. Hai điều chỉnh bù trừ bị so payload theo ID phát hiện; tổng D_NEW vẫn 28000 vì F01/F02 cùng nhóm trong mode đang xét. Dữ liệu gốc của từng dòng là bằng chứng cần giữ, không thể thay bằng tổng nhóm hay tỷ lệ khớp biểu đồ.

**Bài 7.** Từ chối bộ master vì có chồng khoảng. Ngày 30-06 đồng thời thuộc bản D_OLD hiện có và bản vừa thêm; từ 01-07 cũng trùng với D_NEW. Quy tắc chọn `from` lớn nhất chỉ che mâu thuẫn, không chứng minh quan hệ đúng. Cần chủ dữ liệu giải quyết hiệu lực rồi tạo bộ tham chiếu hợp lệ mới.

**Bài 8.** Kết luận đúng: “Bộ fixture tổng hợp ngoại tuyến vượt qua các kiểm tra đã nêu; chưa kiểm chứng trên SAP.” Cần bằng chứng riêng cho đường nạp và trạng thái sử dụng dữ liệu chủ, mô hình/thuộc tính được cung cấp trong InfoProvider và query đúng key date, phân quyền đọc cả fact/master/text với tài khoản thực được phép. Hiệu năng và cách trình bày của công cụ tiêu thụ cũng chưa được oracle đánh giá.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tên trung tâm chi phí giống nhau không đủ để xác nhận cùng đối tượng ở hai nguồn?
2. Nếu manager chỉ là display attribute, có được suy rằng nó dùng độc lập để lọc và drilldown trong query không?
3. Một bộ master không có khóa phiên bản trùng hoàn toàn có chắc không bị chồng hiệu lực không?
4. Vì sao chọn tháng giao dịch trên báo cáo không tự quyết định ngày tra time-dependent navigation attribute?
5. Khi một dòng có text vi nhưng NO_VALID_INTERVAL, hai kết quả ấy có mâu thuẫn nhau không?
6. Vì sao snapshot tham chiếu và thời điểm biết dữ liệu là thông tin khác với ngày hiệu lực nghiệp vụ?
7. Kết quả subset E1/100/A10 đúng có chứng minh Analysis Authorization và quyền đọc text của người dùng không?

<details>
<summary>Đáp án và giải thích câu hỏi tự kiểm tra</summary>

**Câu 1.** Không. Tên là mô tả có thể trùng hoặc thay đổi; danh tính phải so bộ khóa và quy tắc chuẩn hóa được chốt. Trong fixture, cùng cc 000010 ở nguồn/client/area khác nhau vẫn là các đối tượng riêng.

**Câu 2.** Không. Display attribute cung cấp thông tin kèm characteristic; nhu cầu điều hướng cần navigation attribute và điều kiện cung cấp tại InfoObject/InfoProvider thích hợp. Đã nhìn thấy cột không chứng minh khả năng dùng nó như một characteristic độc lập.

**Câu 3.** Không. Hai hàng có from/to khác nhau vẫn có thể cùng chứa một ngày. Unique trên toàn bộ khóa phiên bản chưa kiểm tra giao nhau của khoảng; cần kiểm tra hiệu lực theo cùng khóa đối tượng.

**Câu 4.** Bộ lọc chọn fact nào, còn query key date chọn phiên bản dữ liệu chủ phụ thuộc thời gian. Muốn phân loại theo từng ngày chứng từ phải đặc tả mô hình/tham chiếu thời gian phù hợp, không suy từ việc fact đã được lọc theo tháng.

**Câu 5.** Không. Text và thuộc tính là hai thành phần riêng; text của F11 không phụ thuộc thời gian trong bài, còn thuộc tính chỉ bắt đầu 01-08. Vì vậy có tên vào 01-07 nhưng thiếu phiên bản thuộc tính hợp lệ là đúng hợp đồng.

**Câu 6.** Một bản ghi đến muộn có thể mang hiệu lực từ đầu kỳ. LAB-MD-02 biết thêm quan hệ của 000020 mà LAB-MD-01 chưa có, nhưng ngày nghiệp vụ và fact không đổi. Hai snapshot giúp tái lập hai lần kiểm chứng; chúng không triển khai đầy đủ lịch sử bitemporal.

**Câu 7.** Không. Đó chỉ là phép lọc mảng tổng hợp được tính đúng 9 dòng/40500 VND/900 USD. Quyền thật cần kiểm chứng riêng ở các lớp fact/master/text và công cụ tiêu thụ với danh tính được phép, không thể thay bằng subset hoặc cột bị ẩn.

</details>

## Checklist nghiệm thu

- [ ] Ghi câu hỏi báo cáo, scope, snapshot, mode, ngày tra và ngôn ngữ; không để “mới nhất” thay cho chính sách thời gian.
- [ ] Khóa đối tượng đủ namespace; các mã giữ kiểu chuỗi và số không đầu, không dùng tên hoặc SID làm định danh liên hệ nguồn.
- [ ] Phân biệt department cần nhóm/lọc với manager chỉ hiển thị; không coi preview là bằng chứng query đã hỗ trợ điều hướng.
- [ ] Master không có khoảng đảo/chồng; text duy nhất theo khóa đầy đủ và language; mâu thuẫn bị từ chối thay vì first/last.
- [ ] Phủ đúng biên 30-06/01-07 và khoảng trống của F11; không lẫn query key date với ngày riêng của fact.
- [ ] Giữ đủ 12 ID và toàn bộ payload trước/sau enrichment, kể cả F03 âm và F08 bằng không.
- [ ] Mapping đủ F01–F12 và tổng nhóm khớp kỳ vọng độc lập; tổng 56500 VND và 900 USD được tách, không quy đổi.
- [ ] F06/F07/F08/F11 có nguyên nhân riêng; LAB-MD-01 ghi 4 dòng/11000 VND chưa có nhóm đơn vị hợp lệ.
- [ ] F11 có text không bị coi là đủ master; F12 thiếu vi giữ D_IT và hiển thị khóa đầy đủ đúng chính sách.
- [ ] LAB-MD-02 chỉ chuyển nhóm/text/trạng thái của F06; còn 3 dòng/6000 VND chưa phân loại, không tăng fact hoặc tiền.
- [ ] Tám biến thể sai đều bị phát hiện, gồm nhân text, mất dòng zero và bù trừ payload dù tổng khớp.
- [ ] Bàn giao nêu rõ chưa kiểm chứng load/activation, InfoProvider/query, phân quyền và runtime SAP; không nhận PASS offline là quyền phát hành thật.

## 16. Kết luận

Dữ liệu chủ sẵn sàng cho báo cáo khi có thể trả lời: **đối tượng nào, thuộc tính nào, có hiệu lực ngày nào, theo snapshot nào và thiếu điều gì**. Mã giống nhau chưa chắc là cùng đối tượng; tên hiển thị được chưa chắc thuộc tính hợp lệ; tổng khớp chưa chắc từng chứng từ được diễn giải đúng.

Trong fixture, bảo toàn 12 dòng và tách 56500 VND với 900 USD là điều kiện cần. Điều kiện tiếp theo là đúng mapping theo khóa đầy đủ, đúng chính sách thời gian, không che F06/F07/F08/F11 và giải thích được F06 đổi nhóm khi master đến muộn. Đó là nền tảng để bước sang mô hình báo cáo BW/4HANA có thể kiểm chứng, thay vì chỉ có một bảng kết quả trông hợp lý.

## Tài liệu tham khảo

Các nguồn sau được dùng để đối chiếu khái niệm sản phẩm, không phải nguồn của số liệu giả lập. SAP Learning trình bày mô hình BW/4HANA; các trang Help cần được đọc theo release của hệ thống khi áp dụng thực tế. Việc URL có bản `latest` không chứng minh hệ thống của người học có toàn bộ tính năng tương ứng.

| Nguồn | Phạm vi tham khảo trong bài |
|---|---|
| [Identify the Relationship Between Master Data and Transactional Data](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identify-the-relationship-between-master-data-and-transactional-data_a09a6a14-7c60-4e13-b9d4-1b6044164a0d) | Phân biệt dữ liệu chủ/giao dịch và nhu cầu chọn nguồn giá trị |
| [Attribute](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/98f6db367328436ca0f7bda117cbc050.html) | Vai trò display và navigation attribute; bản Help được đối chiếu có nhãn 2023 SPS09 |
| [Explore Tables of a Master Data-Bearing Characteristic](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/explore-tables-of-a-master-data-bearing-characteristic_d4d5bbeb-84c6-4674-ad1b-b433c424868c) | SID, compounding và sự tách biệt các thành phần master |
| [Editing General Settings](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/88a51330c046426091f3730d0c42c0de.html?version=latest) | Chỉ dùng đoạn Compounds về định danh duy nhất; trang thuộc hướng dẫn BPC 11.1 Embedded trên BW/4HANA 2023 SPS00, không suy rộng mọi thiết lập |
| [Creating Simple Queries](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/creating-simple-queries_c7050a49-817d-4b2e-943c-c4ab8636be4e) | Key date của query đối với dữ liệu chủ phụ thuộc thời gian |
| [Identify Tracking History Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identify-tracking-history-scenarios_b98a1395-4f8c-44c1-915d-0d977c6b0d73) | Cách nhìn lịch sử/hiện tại/theo ngày khóa và temporal join |
| [Working with InfoObjects](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-infoobjects_db9abb8f-259b-4364-a87a-1e1b414de0fc) | Phân biệt cách cập nhật master, không đồng nhất tải và kích hoạt |
| [Implement Changes to Master Data](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/implement-changes-to-master-data_a2d99ba5-2ae8-462b-8529-c791aa587463) | Thận trọng với thay đổi định nghĩa và dữ liệu đã có |

Các quy tắc `@MISSING_MASTER`, snapshot LAB-MD-01/02, chính sách không fallback ngôn ngữ, bộ bốn namespace, phép giữ fact và tám biến thể sai là thiết kế học tập tự tạo. Chúng không được gán cho SAP như hành vi mặc định hoặc kết quả kiểm chứng hệ thống.

