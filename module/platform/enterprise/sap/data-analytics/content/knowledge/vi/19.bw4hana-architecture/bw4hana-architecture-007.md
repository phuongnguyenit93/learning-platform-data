# Xác minh DataSource, trường khóa và cơ chế delta

> **Trọng tâm bài học:** Kiểm chứng đúng DataSource, grain và dạng ảnh delta trước khi kết luận số liệu BW/4HANA đáng tin cậy. **Nguyên tắc cốt lõi:** Đối chiếu từng khóa tại cùng phạm vi và điểm cắt; tách danh tính chứng từ khỏi sự kiện chuyển dữ liệu, đồng thời chỉ áp dụng phép toán phù hợp hợp đồng nguồn–đích đã có bằng chứng.

## Mục tiêu học tập

- Lập hồ sơ DataSource gắn danh tính provider, release và bằng chứng áp dụng.
- Phân biệt khóa công bố, khóa nghiệp vụ, khóa cập nhật đích và định danh lần chuyển dữ liệu.
- Đối chiếu delta extractor, generic delta CDS và CDC CDS mà không gán chung record modes.
- Tính trạng thái dòng và tổng riêng từng tiền tệ sau tạo, sửa, xóa và tạo lại.
- Kiểm chứng phát lại, ảnh cũ, xung đột danh tính và delete thiếu khóa bằng fixture trong bộ nhớ.
- Viết kết luận phân biệt bằng chứng lab đã đạt với khả năng SAP thật còn chưa xác minh.

## 1. Bài toán: nạp thành công chưa chắc báo cáo đã đúng

Một báo cáo chứng từ trong BW/4HANA có tổng tiền khớp hôm qua nhưng lệch hôm nay. DTP không báo lỗi. Ba khả năng cần phân biệt là nguồn không phát thay đổi, nguồn có phát nhưng mất một phần khóa, hoặc đích diễn giải sai ảnh delta. Chạy lại tải mà chưa phân biệt ba khả năng có thể làm sai lệch lớn hơn.

Bài này thuộc chương **Kiến trúc BW/4HANA** của module **SAP Data Analytics**. Đích đến là kiểm chứng đường đi từ chứng từ SAP đến trạng thái dữ liệu dùng cho báo cáo. Kết luận phải dựa trên danh tính provider, cấu trúc trường, hợp đồng delta và đối chiếu từng khóa, không dựa vào tên đối tượng có vẻ quen thuộc.

**Ranh giới thực hành:** toàn bộ chứng từ, mã hệ thống, phiên bản sự kiện và trạng thái trong bài là giả lập. Không có endpoint, tài khoản, mật khẩu, RFC destination hay kết nối SAP. Không thực hiện trích xuất, khởi tạo subscription, chạy DTP, kích hoạt CDC, sửa annotation, thay đổi cấu hình hoặc triển khai đối tượng. Mã JavaScript chỉ xử lý các mảng và Map trong bộ nhớ; không mô phỏng toàn bộ runtime SAP.

Bài không chọn sẵn một DataSource SAP chuẩn cho mọi hệ thống. Tên provider, trường khóa và delta thực tế cần tài liệu đúng sản phẩm, release và đối tượng. Khi chưa có bằng chứng đó, trạng thái thích hợp là **chưa xác minh**, không phải tự suy ra từ một ví dụ.

## 2. Hồ sơ DataSource: xác minh đối tượng trước khi đếm dữ liệu

### 2.1. DataSource không chỉ là một tên

SAP mô tả DataSource là tập trường phục vụ truy cập, trích xuất và chuyển dữ liệu vào BW/4HANA. Vì vậy, cùng nhãn nghiệp vụ trên báo cáo chưa đủ chứng minh hai nguồn có cùng cấu trúc hoặc cùng hợp đồng thay đổi. [SAP Help: DataSource](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/5ea8f318d3304d6aa633f7757ed92de3.html)

Một phiếu xác minh nên giữ riêng các thành phần sau. Đây là mẫu hồ sơ thiết kế, không phải danh sách trường bắt buộc trong một bảng SAP:

| Nhóm bằng chứng | Cần ghi nhận | Điều không được tự suy ra |
|---|---|---|
| Danh tính nguồn | Sản phẩm, release, client/phạm vi tenant, mã nguồn trong kiến trúc | Hai mã chứng từ giống nhau thuộc cùng hệ thống |
| Danh tính provider | ODP context hoặc loại nguồn, tên kỹ thuật provider, DataSource phía BW | Tên CDS entity luôn trùng tên ODP provider |
| Hiệu lực tài liệu | Link tài liệu, phiên bản áp dụng, ngày kiểm chứng | Trang hướng dẫn của release khác cũng áp dụng nguyên trạng |
| Cấu trúc trường | Tên kỹ thuật, kiểu, độ dài, chuyển đổi, tiền tệ/đơn vị tham chiếu | Nhãn “Amount” đủ để cộng số liệu |
| Khóa | Khóa công bố và mô tả grain, vai trò từng trường | Cờ key là chứng nhận duy nhất cho mọi kết quả join |
| Delta | Delta process, record modes, thứ tự, hành vi xóa, phạm vi filter | Có timestamp là có CDC hoặc có delete |
| Đích | Khóa cập nhật, quy tắc MOVE/SUM, điểm đối chiếu sau xử lý | DTP thành công đồng nghĩa đích đã ở trạng thái báo cáo mong muốn |
| Vận hành | Quan hệ baseline, subscription, request và khả năng phục hồi đã được phê duyệt | Có thể tải lại dữ liệu cũ vô thời hạn |

Với một hồ sơ do nhóm khác cung cấp, kiểm tra nó có nói rõ **đối tượng và phiên bản** hay chỉ có ảnh chụp một tab. Một ảnh chụp “delta enabled” không trả lời đầy đủ ảnh nào được gửi, xóa được gửi thế nào, và dữ liệu nào có thể không xuất hiện.

### 2.2. Trường khóa trong metadata cần được đọc đúng ngữ cảnh

Tài liệu chỉnh danh sách trường DataSource của SAP có phân biệt thuộc tính chuyển trường và thuộc tính key. Trong kiểm chứng, phải ghi nhận cả việc trường tồn tại lẫn việc nó có được chuyển sang BW hay không. Bài này chỉ đọc ý nghĩa các thuộc tính trong tài liệu, không hướng dẫn thay đổi chúng. [SAP Help: Editing the Field List and Field Properties](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/2ecc32cf53614be7b3eb43b46d83f208.html?version=latest)

Ví dụ đánh giá một hồ sơ:

- Có trường dòng chứng từ ở nguồn nhưng không được chuyển: chưa thể chứng minh đích giữ được grain dòng.
- Có amount nhưng thiếu trường currency tham chiếu: chưa thể xác nhận tổng tiền có ý nghĩa.
- Có key đủ trong cấu trúc nhưng transformation cắt ngắn mã: hợp đồng nguồn có thể đúng, ánh xạ đích vẫn sai.
- Có record mode nhưng bị loại trước điểm cập nhật: cần xem lại ý nghĩa thay đổi, không thể chỉ kiểm tra các cột nghiệp vụ.

Mỗi thiếu sót cần ghi vào đúng lớp. “Provider sai khóa” khác với “đích bỏ mất một thành phần khóa”; cách giải quyết không giống nhau.

### 2.3. Luồng quyết định kiểm chứng offline

```mermaid
flowchart TD
    A["Hồ sơ provider và release"] --> B{"Đủ bằng chứng áp dụng?"}
    B -->|Không| H["HOLD: liệt kê bằng chứng thiếu"]
    B -->|Có| C["Chốt grain và ánh xạ đủ khóa"]
    C --> D["Đọc hợp đồng ảnh delta và thứ tự"]
    D --> E["Đối chiếu phép cập nhật của đích"]
    E --> F["Cố định baseline và điểm cắt"]
    F --> G["Thử tạo sửa xóa phát lại bằng fixture"]
    G --> I["So tập khóa từng giá trị và nhóm tiền tệ"]
    I --> J{"Có lệch hoặc thiếu bằng chứng?"}
    J -->|Có| H
    J -->|Không| K["PASS trong phạm vi bằng chứng đã kiểm"]
```

Sơ đồ mô tả việc đọc hồ sơ và kiểm fixture, không chỉ thị mở kết nối. Nhánh PASS của fixture chỉ dẫn đến kết luận lab; chuyển sang xác minh SAP thật cần phạm vi, bằng chứng và phê duyệt riêng.

## 3. Bốn loại danh tính không được trộn lẫn

### 3.1. Grain nghiệp vụ là câu mô tả một dòng đại diện cho điều gì

Grain phải viết thành câu trước khi ghép trường. Ví dụ giả lập của bài:

> Một dòng biểu diễn trạng thái hiện tại của một dòng chứng từ, trong một hệ thống nguồn, client, công ty và năm tài chính cụ thể.

Câu này chưa áp dụng cho dữ liệu phân tách theo ledger, valuation, schedule line hay loại tiền. Nếu provider thực tế có các mức chi tiết đó, grain phải bổ sung và khóa phải được đánh giá lại. Không được dùng khóa của bài cho một extractor khác chỉ vì đều có số chứng từ.

### 3.2. Bốn lớp cần đối chiếu

| Lớp | Câu hỏi cần trả lời | Ví dụ trong bài |
|---|---|---|
| Khóa công bố của provider | Tài liệu/metadata nói các trường nào định danh bản ghi? | Không giả định từ một provider SAP thực |
| Khóa nghiệp vụ ở grain đã chọn | Hai dòng nào thực sự là cùng đối tượng cần cập nhật? | source + client + company + fiscalYear + document + item |
| Khóa cập nhật tại đích | Các trường nào quyết định ghi đè hoặc tách dòng? | Cùng bộ sáu trường, theo hợp đồng lab |
| Định danh chuyển dữ liệu | Hai lần nhận là cùng một sự kiện hay hai thay đổi hợp lệ? | eventId giả lập, tách khỏi khóa chứng từ |

Khóa chứng từ không phải khóa sự kiện. Một dòng chứng từ có thể được sửa nhiều lần hợp lệ. Ngược lại, cùng một sự kiện có thể được chuyển lại mà không tạo ra một giao dịch kinh tế mới.

Trong CDS view entity, khai báo các phần tử key không tự bảo đảm các dòng kết quả là duy nhất. Vì vậy, cần kiểm chứng grain và cardinality của kết quả, đặc biệt khi có join. Đây không phải lý do bỏ qua metadata key, mà là lý do không coi metadata là phép kiểm dữ liệu duy nhất. [SAP Help: CDS View Entity, SELECT, element](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-select-element?locale=en-US&state=PRODUCTION&version=latest)

### 3.3. Phản ví dụ khóa thiếu

Hai dòng dưới đây đều hợp lệ trong fixture:

| source | client | company | fiscalYear | document | item | amountMinor |
|---|---|---|---|---|---|---:|
| LAB_A | 100 | C100 | 2026 | D100 | 001 | 100000 |
| LAB_A | 100 | C100 | 2026 | D100 | 002 | 60000 |

Nếu đích dùng document làm khóa, dòng thứ hai có thể ghi đè dòng thứ nhất. Nếu thêm item nhưng bỏ source, dòng từ LAB_B có thể ghi đè LAB_A. Nếu bỏ fiscalYear, chứng từ năm 2025 và 2026 có thể đụng nhau.

Không nên “sửa” bằng cách gắn số thứ tự dòng tải vào khóa nghiệp vụ. Cách đó làm các lần tải thành các bản ghi khác nhau, nhưng không giải quyết câu hỏi dòng nào phải được cập nhật khi cùng chứng từ thay đổi.

### 3.4. Chuẩn hóa mà không làm hỏng danh tính

Trong bài, mọi thành phần khóa là chuỗi. Giá trị "001" không được tự đổi thành số 1. Đây là quy ước của fixture để không mất biểu diễn mã.

Khi thiết kế kiểm chứng cho provider thực, cần bằng chứng cho conversion exit, độ dài, khoảng trắng và biểu diễn client, không áp dụng quy tắc chuẩn hóa tùy ý. Tốt nhất kiểm tra cả trước và sau ánh xạ. Hai mã khác nhau ở nguồn nhưng bị gom thành một mã tại đích là lỗi mất thông tin, dù tổng tiền tình cờ chưa lệch.

## 4. Delta là hợp đồng của provider, không phải một nút chung

### 4.1. Tách ba câu hỏi

1. **Thay đổi được nhận biết bằng gì?** Ví dụ logic extractor, trường thời gian hoặc CDC.
2. **Thay đổi được chuyển dưới dạng nào?** Ví dụ after image hay cặp before/after.
3. **Đích áp dụng thay đổi bằng cách nào?** Ví dụ cập nhật trạng thái theo khóa hay cộng biến động.

Một cơ chế nhận biết đúng không cứu được cách cập nhật sai. CDC có thể nhận ra một dòng đổi từ 100 thành 120, nhưng nếu đích cộng 120 vào 100 thì kết quả vẫn là 220.

### 4.2. Bảng phân biệt provider

| Họ nguồn | Bằng chứng tối thiểu cần có | Kết luận chỉ được đưa ra khi có bằng chứng |
|---|---|---|
| Extractor qua ODP_SAP | Tài liệu extractor cụ thể, delta process, record modes, serialization | Dạng ảnh, cách nhận biết thay đổi và hỗ trợ xóa của extractor đó |
| CDS generic delta | Trường byElement, kiểu/thời gian cập nhật, annotation liên quan xóa và độ trễ | Thay đổi nào được trường thời gian phản ánh, xóa nào được nhận biết |
| CDS CDC | Mapping bảng và phần tử view, vai trò bảng, hạn chế mô hình, release | Những thay đổi bảng nào làm phát sinh dòng CDS tương ứng |
| Nguồn chỉ full | Hợp đồng snapshot, tính đầy đủ, phạm vi và mốc dữ liệu | So sánh snapshot có thể có ý nghĩa trong phạm vi nào |

Bảng là khung kiểm chứng. Nó không cấp quyền mở hệ thống hay kích hoạt một cơ chế.

### 4.3. Extractor ODP_SAP: không gán chung một cơ chế

Trong tài liệu SAP Learning, delta process là thuộc tính DataSource, bao gồm dạng record và yêu cầu thứ tự. SAP minh họa 2LIS_02_ITM với ABR và 0FI_GL_4 với AIE; chúng không cùng cách xác định delta tại ứng dụng. Đây là ví dụ chính thức để thấy tính đặc thù của provider, không phải lựa chọn extractor cho fixture này. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Với một extractor cụ thể, phiếu kết luận phải ghi cả điều biết và điều chưa biết:

- Đã biết tên process nhưng chưa biết hành vi xóa: **chưa đủ**.
- Đã biết có before/after nhưng chưa biết thứ tự phải giữ ở mức request hay package: **chưa đủ**.
- Đã biết cập nhật ở nguồn nhưng không có trường hợp nghiệp vụ sửa hồi tố: **chưa đủ** để chốt phạm vi đối chiếu.
- Chỉ có tài liệu extractor cùng tên trên hệ thống cũ: cần xác minh khả năng áp dụng cho release đang xét.

### 4.4. CDS generic delta: thời gian không phải khóa, cũng không phải bằng chứng xóa

Annotation byElement xác định phần tử dùng cho generic delta. Tài liệu SAP nêu phần tử kiểu ngày hoặc UTC timestamp; maxDelayInSeconds đề cập khoảng trễ giữa lấy timestamp và database commit. detectDeletedRecords liên quan việc nhận biết tổ hợp khóa không còn trong view; ignoreDeletionAfterDays giới hạn phạm vi nhận biết theo tuổi dữ liệu. Các thuộc tính này phải được đọc cùng nhau. [SAP Help: Analytics Annotations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/44ec04bc8de24103b400d261fde99462/c2dd92fb83784c4a87e16e66abeeacbd.html?locale=en-US&state=PRODUCTION&version=2023.latest)

Cần đặt những câu hỏi kiểm chứng riêng:

- Việc sửa trường quan trọng có luôn làm đổi phần tử byElement không?
- Thay đổi ở bảng được join có được phản ánh trong trường đó không?
- Giá trị rỗng hoặc thời gian ghi chậm có nằm trong hợp đồng được tài liệu mô tả không?
- Việc biến mất khỏi view là do xóa, filter, phân quyền hay thay đổi mô hình?
- Phạm vi dữ liệu cũ có nằm ngoài chính sách nhận biết xóa không?

Không viết một câu SQL "timestamp > lần cuối" rồi gọi đó là thuật toán generic delta chuẩn SAP. Bài không tái hiện watermark, safety interval, hashing hay hành vi nội bộ của framework. Một mô hình lab đơn giản không chứng minh được khả năng bắt đủ commit đến muộn của nguồn thực.

### 4.5. CDS CDC: phải kiểm chứng mapping, không chỉ nhìn chữ automatic

SAP Learning giải thích CDC ghi nhận thay đổi tại bảng, rồi tái dựng bản ghi CDS theo tổ hợp khóa. Với insert/update, bản ghi đầy đủ được chuyển vào ODQ; delete có thể là bản ghi chỉ chứa khóa và chỉ báo xóa. View đơn giản và view có join có yêu cầu mapping khác nhau. [SAP Learning: Loading Data Using ABAP CDS Views](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/loading-data-using-abap-cds-views)

Một hồ sơ CDC có giá trị phải trả lời: bảng nào được theo dõi, phần tử nào ánh xạ khóa, thay đổi ở bảng phụ có ảnh hưởng dòng nào, và mô hình có nằm trong giới hạn hỗ trợ của release không.

SAP cũng minh họa trường hợp không đưa một số bảng tham chiếu vào CDC mapping để tránh kích hoạt delta trên toàn bộ dữ liệu liên quan. Vì vậy, một giá trị hiển thị thay đổi ở bảng tham chiếu không mặc nhiên bảo đảm mọi dòng nghiệp vụ được phát lại. Cần đọc mapping cụ thể. [SAP Learning: Working with ODP Context, CDS view based extraction](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-odp-context-cds-view-based-extraction_f01df9a0-0e79-4d76-be38-d2cfac4dde42)

### 4.6. Không mượn ảnh của extractor khác cho CDS

Tài liệu BW/4HANA 1.0 cho ODP ABAP_CDS nêu delta dạng after image, với process AIM/AIMD. Vì vậy, không lấy ví dụ ABR của một extractor rồi đòi CDS phải gửi before image giống hệt. Hành vi delete phải được xác nhận theo provider và cơ chế CDS đang dùng; trang release cũ này không thay cho bằng chứng hỗ trợ của hệ thống hiện tại. [SAP Help: Transferring Data from SAP Systems via ODP, ABAP CDS Views — BW/4HANA 1.0](https://help.sap.com/docs/SAP_BW4HANA/b3701cd3826440618ef938d74dc93c51/af11a5cb6d2e4d4f90d344f58fa0fb1d.html?locale=en-US)

**Quy tắc quyết định:** nếu hồ sơ nguồn không xác định đủ semantics, dừng kết luận “delta đúng”. Vẫn có thể hoàn thành thiết kế fixture và ghi rõ bằng chứng còn thiếu, nhưng không công bố nguồn thực đã được kiểm chứng.

## 5. Đọc record mode và chọn phép toán phù hợp

### 5.1. Bảng ý nghĩa, không phải danh sách mode mà mọi nguồn đều phát

| Mode | Ý nghĩa khái quát | Điểm cần tránh |
|---|---|---|
| " " | After image: trạng thái sau thay đổi | Không mặc định cộng toàn bộ giá trị |
| X | Before image | Không tự đảo dấu lần hai |
| N | New image | Không suy ra mọi insert đều có mode N |
| A | Additive image | Không ghi đè như một trạng thái đầy đủ |
| R | Reverse image | Không coi như key-only delete |
| D | Delete image, có thể chỉ chứa khóa | Không đòi luôn có amount/currency |

Bảng đối chiếu record mode và biểu diễn ODP được SAP công bố; tập mode thực tế phụ thuộc provider. [SAP Help: Extractor RecordMode](https://help.sap.com/docs/SUPPORT_CONTENT/eim/3361405908.html)

### 5.2. Ví dụ số học tách khỏi quy ước mã hóa

Giả sử một dòng có giá trị cũ 100 và mới 120:

- Hợp đồng **trạng thái**: thay 100 bằng 120.
- Hợp đồng **biến động cộng**: cộng +20 vào 100.
- Hợp đồng **cặp ảnh phục vụ tổng hợp**: triệt tiêu đóng góp cũ 100 rồi thêm đóng góp mới 120.

Ba cách có thể đưa đến cùng kết quả 120, nhưng đầu vào không thể tráo đổi. Nhận 120 rồi cộng vào 100 cho ra 220 là sai với hợp đồng trạng thái. Nhận +20 rồi ghi đè thành 20 là sai với hợp đồng biến động.

Biểu diễn "-100" trong ví dụ là **đóng góp số học đã chuẩn hóa** để giải thích phép triệt tiêu, không phải chỉ dẫn nhân thêm -1 vào mọi bản ghi X của SAP. Trước khi xử lý cần biết giá trị đang ở dạng thô nào và framework đã áp dụng dấu hay chưa.

### 5.3. Đích phải phù hợp ảnh delta

SAP phân biệt khả năng cập nhật của các loại DataStore object và quy tắc MOVE/SUM. After image cần đường cập nhật ghi đè phù hợp; cộng trực tiếp after image vào đích tổng hợp không phải cách thay thế an toàn. Delete image cũng có yêu cầu xử lý ở bước activation của loại đích phù hợp. Đây là lý do phải đánh giá cả nguồn và đích, không chỉ cờ delta. [SAP Learning: Delta Process Properties, target handling](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Bài không tạo hay đổi ADSO. Trong fixture, Map chỉ là mô hình trạng thái để kiểm tra phép toán. Nó không đại diện cho inbound table, active table, change log, request rollback hoặc activation của BW/4HANA.

## 6. Khởi tạo, phạm vi và phát lại: cùng một tổng chưa đủ

### 6.1. Baseline và delta cần cùng hợp đồng

Một baseline đầy đủ nhưng delta chỉ phủ một phần công ty sẽ gây lệch sau vài ngày. Một delta hoàn hảo nhưng baseline thiếu lịch sử cũng không tạo ra trạng thái đầy đủ.

Trong thiết kế kiểm chứng, cần cố định:

1. Grain và tập trường.
2. Phạm vi nguồn, client, công ty, năm và các bộ lọc.
3. Mốc baseline và mốc kết thúc quan sát.
4. Quy tắc đối với dòng thay đổi ra khỏi phạm vi.
5. Điểm đo ở đích: đang kiểm số dòng nhận hay trạng thái đã áp dụng.
6. Bằng chứng về tính đầy đủ của snapshot dùng làm đáp án.

SAP Learning lưu ý filter nên dùng đặc tính không thay đổi trong bản ghi nguồn; tài liệu cũng mô tả rủi ro khoảng trống giữa full load và delta initialization. Những điểm này cần được kiểm chứng theo phương án vận hành được phê duyệt, không tự khắc phục bằng cách chạy lại init. [SAP Learning: Implementing Delta Loads with ODP_SAP](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap)

### 6.2. Ba tình huống dễ nhầm

**Phát lại cùng gói:** nhận lại đúng thay đổi đã xử lý. Không được tự biến thành tăng tiền lần nữa.

**Hai sửa đổi hợp lệ cùng khóa:** số tiền có thể giống nhau nhưng hai thay đổi vẫn là hai sự kiện khác nhau. Không được xóa bớt chỉ vì payload nghiệp vụ giống nhau.

**Ảnh cũ đến sau ảnh mới:** chỉ ghi đè theo thứ tự đến có thể đưa đích quay về trạng thái cũ. Phải giữ đúng semantics thứ tự của provider và quy trình phục hồi được hỗ trợ.

Không lấy thời gian người dùng sửa chứng từ làm số thứ tự chuyển dữ liệu nếu chưa có hợp đồng bảo đảm. Trong fixture, version là số tăng theo từng khóa do người viết lab cấp sẵn; nó **không phải** cột tiêu chuẩn của DataSource hay con trỏ ODQ.

### 6.3. Giới hạn phục hồi

ODQ không phải kho lưu trữ vô hạn để tùy ý dựng lại lịch sử. Việc dữ liệu còn có thể lấy lại phụ thuộc trạng thái subscriber, request và chính sách lưu giữ. Bài chỉ yêu cầu ghi nhận giới hạn này trong hồ sơ, không cung cấp thao tác xóa request, reset queue hoặc thay đổi retention. [SAP Learning: ODQ and delta management](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap)

Một kế hoạch khắc phục an toàn cần được chủ hệ thống xem xét riêng khi có bằng chứng thực tế. “Xóa tất cả rồi nạp lại” không phải kết luận mặc định của bài kiểm chứng.

## 7. Tình huống thực hành offline: trạng thái dòng chứng từ

### 7.1. Hợp đồng fixture LAB_DOC_STATE_V1

Tên này hoàn toàn giả lập, không phải DataSource SAP chuẩn.

| Thuộc tính | Hợp đồng của fixture |
|---|---|
| Ý nghĩa dòng | Một trạng thái dòng chứng từ theo grain ở mục 3 |
| Khóa K | source, client, company, fiscalYear, document, item |
| Kiểu khóa | Chuỗi không rỗng, giữ nguyên biểu diễn mã |
| Dữ liệu trạng thái | currency và amountMinor |
| Tiền tệ | VND và USD, không quy đổi giữa hai đồng |
| amountMinor | Số nguyên an toàn JavaScript; VND tính bằng đồng, USD tính bằng cent trong lab |
| Baseline | T0, ảnh đầy đủ do đề bài cung cấp, mỗi khóa version 1 |
| Delta | Chỉ " " và D; " " là toàn bộ trạng thái, D là xóa theo khóa |
| eventId | Định danh sự kiện do lab cấp; chỉ có ý nghĩa trong một fixture này |
| version | Số nguyên dương tăng theo từng K, chỉ dùng cho kiểm thử offline |
| Delete | Có thể chỉ có sáu trường khóa, không có currency/amountMinor |
| Tombstone | Giữ version mới nhất của khóa đã xóa để thử chống ảnh cũ sống lại |
| Snapshot đáp án | Danh sách trạng thái cuối được khai báo độc lập ở mục tự đối chiếu |
| Phạm vi | Tất cả dòng trong fixture, không có filter hay phân quyền động |

VND và USD được giữ trong các nhóm riêng. 5000 USD-minor là 50,00 USD trong giả định của lab, không phải 5000 USD. Không áp dụng quy ước amountMinor này để diễn giải các cột tiền SAP thực; ở nguồn thực còn phải kiểm chứng kiểu dữ liệu, currency reference và quy tắc biểu diễn.

Đây là mô hình giáo dục để phơi bày lỗi khóa và lỗi phép toán. Nó **không** khẳng định SAP phát eventId/version như vậy, không kiểm chứng CDC mapping thật, không chứng minh exactly-once cho một kiến trúc thực.

### 7.2. Baseline T0

Dấu gạch trong bảng sau chỉ là cách rút gọn trình bày; mỗi ô là một thành phần riêng, không ghép chuỗi để lưu khóa.

| ref | source | client | company | fiscalYear | document | item | currency | amountMinor |
|---|---|---|---|---|---|---|---|---:|
| k1 | LAB_A | 100 | C100 | 2026 | D100 | 001 | VND | 100000 |
| k2 | LAB_A | 100 | C100 | 2026 | D100 | 002 | VND | 60000 |
| k3 | LAB_A | 100 | C100 | 2026 | D101 | 001 | VND | 40000 |
| k4 | LAB_A | 100 | C200 | 2026 | D100 | 001 | VND | 70000 |
| k5 | LAB_B | 100 | C100 | 2026 | D100 | 001 | VND | 90000 |
| k6 | LAB_A | 100 | C100 | 2026 | D200 | 001 | USD | 5000 |
| k7 | LAB_A | 100 | C100 | 2025 | D100 | 001 | VND | 30000 |
| k8 | LAB_A | 200 | C100 | 2026 | D100 | 001 | VND | 20000 |

Khóa mới k9 dùng source LAB_A, client 100, company C100, fiscalYear 2026, document D102, item 001.

Các dòng cố ý trùng document để tạo phản ví dụ. Chúng không phải dữ liệu trùng. Loại bỏ chúng bằng DISTINCT trên document sẽ làm mất chứng từ hợp lệ.

### 7.3. Các batch delta

" " được viết thành AFTER trong bảng để dễ đọc; trong mã vẫn là một dấu cách. Amount và currency vắng ở D là hợp lệ theo hợp đồng lab.

| batch | eventId | ref | version | mode | currency | amountMinor | Ý nghĩa |
|---|---|---|---:|---|---|---:|---|
| B1 | e1 | k1 | 2 | AFTER | VND | 120000 | Sửa dòng có sẵn |
| B1 | e2 | k3 | 2 | D | Không gửi | Không gửi | Xóa dòng |
| B1 | e3 | k9 | 1 | AFTER | VND | 50000 | Tạo dòng mới |
| B1 | e4 | k6 | 2 | AFTER | USD | 6500 | Sửa dòng USD |
| B2 | e5 | k2 | 2 | AFTER | VND | 55000 | Giảm giá trị |
| B2 | e6 | k1 | 3 | AFTER | VND | 130000 | Sửa tiếp cùng khóa |
| B2 | e7 | k9 | 2 | D | Không gửi | Không gửi | Xóa dòng vừa tạo |
| B3 | e8 | k9 | 3 | AFTER | VND | 45000 | Tạo lại sau xóa |
| B3 | e9 | k3 | 3 | D | Không gửi | Không gửi | Xác nhận xóa mới trên khóa đã vắng |

e9 không phải bản sao e2: eventId và version đều khác. Nó không đổi tổng nhưng vẫn là sự kiện hợp lệ của fixture. Điều này giúp tách “không đổi số liệu” khỏi “sự kiện bị lặp”.

### 7.4. Các phép thử bổ sung

Sau B3, lần lượt đưa vào các trường hợp:

| Ca | Đầu vào | Điều cần kiểm tra |
|---|---|---|
| P1 | Phát lại đúng B1 | Không đổi trạng thái cuối |
| P2 | e10: k1 AFTER version 2, amount 120000 | Không được ghi đè version 3 |
| P3 | e11: k9 AFTER version 1, amount 50000 | Không được quay về lần tạo trước |
| P4 | Dùng lại e1 nhưng amount đổi thành 121000 | Xung đột danh tính sự kiện, không coi là duplicate hợp lệ |
| P5 | Sự kiện D thiếu item | Bị từ chối trước khi xóa |
| P6 | Sự kiện AFTER có mode X | Bị từ chối vì ngoài hợp đồng fixture |
| P7 | Sự kiện AFTER thiếu currency | Bị từ chối vì thiếu trạng thái đầy đủ |
| P8 | e12: k1 AFTER version 3 với eventId mới | Không tự chọn một ảnh trong xung đột version |
| P9 | Phát lại e8 sau B3 | Không tạo thêm dòng k9 |
| P10 | e13: k3 AFTER version 1 sau khi đã xóa | Không được hồi sinh dòng đã có tombstone version 3 |

Các ca chỉ kiểm tra bộ xử lý mô hình. Hợp đồng fixture chủ động từ chối xung đột version; không suy diễn đây là hành vi SAP mặc định.

### 7.5. Sản phẩm mẫu: hồ sơ nghiệm thu LAB_DOC_STATE_V1

**Bối cảnh và đầu vào:** nhóm báo cáo cần phân biệt mất dòng với sai phép cập nhật mà không truy cập SAP. Hồ sơ nhận đúng tám dòng T0, ba batch B1–B3 và P1–P10 ở trên. Người kiểm chỉ chịu trách nhiệm quy tắc lab; tên provider thật, release, mapping và quyền nguồn chưa được cung cấp.

**Đầu ra bàn giao hoàn chỉnh** gồm hợp đồng mục 7.1, snapshot đích theo từng K, bảng mốc T0–B3, bảng ca âm, oracle mục 8 và phiếu quyết định sau. Tất cả là dữ liệu giả lập, không có chỉ thị vận hành SAP:

| Hạng mục phiếu quyết định | Giá trị chốt cho lần kiểm này |
|---|---|
| Mã mô hình và điểm cắt | LAB_DOC_STATE_V1; T0 đến hết B3, sau đó thử riêng P1–P10 |
| Grain và K | Một trạng thái dòng chứng từ; source + client + company + fiscalYear + document + item |
| Hợp đồng cập nhật | AFTER thay toàn bộ trạng thái tại K; D xóa tại K; không chấp nhận mode khác |
| Thứ tự và phát lại trong lab | version tăng theo K; eventId cùng payload là duplicate; xung đột bị từ chối |
| Kết quả cuối | 8 dòng; k3 vắng với tombstone 3; k9 tồn tại ở version 3, amountMinor 45000 VND |
| Kiểm số liệu | VND 440000 đồng; USD 6500 cent = 65,00 USD; không cộng chéo tiền tệ |
| Kiểm danh tính và giá trị | missing = 0, extra = 0, changed = 0 so với snapshot độc lập |
| Kiểm sự kiện | 9 APPLIED, 5 DUPLICATE, 8 rejected; ca bị từ chối không đổi rows/versions/seen |
| Quyết định lab | PASS khi đồng thời đạt mọi tiêu chí ở bảng dưới, không chỉ tổng tiền |
| Quyết định đối với SAP thật | CHƯA XÁC MINH: thiếu hồ sơ provider/release, ánh xạ, quyền, runtime và bằng chứng nguồn đầy đủ |

**Vì sao chọn thiết kế này?**

1. Sáu thành phần K giữ được các va chạm cố ý giữa nguồn, client, công ty, năm và dòng; khóa rút gọn chỉ cho ba hoặc bốn tổ hợp trong baseline thay vì tám.
2. eventId tách khỏi K để e1/e6 là hai sửa đổi hợp lệ, còn phát lại e1 không làm tăng tiền. So chữ ký payload tránh bỏ qua xung đột P4.
3. Version và tombstone là điều kiện rõ của lab để thử ảnh cũ và tạo lại sau xóa; không trình bày chúng như trường hoặc cơ chế SAP tiêu chuẩn.
4. Snapshot đáp án và tổng từng currency cho hai lớp bằng chứng khác nhau. Đối chiếu K/giá trị bắt được lỗi bù trừ mà tổng duy nhất bỏ sót.

| Tiêu chí | Given | When | Then |
|---|---|---|---|
| AC1 — Khởi điểm | T0 và K đầy đủ | Đọc snapshot lab | Có 8 K riêng, VND 410000 và USD 5000 minor |
| AC2 — Sửa và xóa | Trạng thái T0 | Áp B1 theo hợp đồng | Có 8 dòng; k3 vắng; VND 440000 và USD 6500 minor |
| AC3 — Tạo lại | Đã áp B2 | Áp B3 | Có 8 dòng; k9=45000, version 3; k3 vẫn vắng |
| AC4 — Nhận lại | Đã áp B3 | Phát lại B1 rồi e8 | Có 5 DUPLICATE; dữ liệu và versions/seen không đổi |
| AC5 — Đầu vào sai | Trạng thái sau B3 ổn định | Thử riêng tám ca âm P2–P8 và P10 | Đúng mã từ chối ở mục 9; mỗi ca giữ nguyên rows/versions/seen |
| AC6 — Nghiệm thu | Snapshot cuối do đề cung cấp độc lập | So K, giá trị và nhóm tiền | missing/extra/changed đều 0; không nâng PASS lab thành PASS SAP |

**Các nhánh ngoại lệ:** P5 thiếu item phải bị từ chối trước mutation, không xóa rộng theo document. Nếu tổng VND vẫn đúng nhưng mất k4 và thừa một K khác cùng 70000, phiếu kết luận FAIL về tập khóa; giữ bằng chứng missing/extra, không tự chạy lại nguồn hay sửa cấu hình. Nếu không có hồ sơ provider thật, ghi CHƯA XÁC MINH cho phần SAP dù toàn bộ ca lab PASS.

## 8. Bộ kiểm chứng quyết định trong bộ nhớ

Phần này là lời giải có thể chạy độc lập bằng JavaScript chuẩn. Không có thư viện bên ngoài, lệnh cài đặt, truy cập file, mạng, cơ sở dữ liệu hay đồng hồ. Sao chép toàn bộ một khối dưới đây vào môi trường JavaScript offline được phép của bạn. Mã không thay đổi cấu hình môi trường.

Các biến ref, eventId, version và phase chỉ thuộc lab. Cơ chế kiểm tra phiên bản là hàng rào kiểm thử được thiết kế cho fixture, không thay thế serialization hoặc quản lý request của BW/4HANA.

<!-- OFFLINE_ORACLE_BEGIN -->
```javascript
"use strict";
const K = ["source", "client", "company", "fiscalYear", "document", "item"];
const clone = x => JSON.parse(JSON.stringify(x));
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
function assert(ok, label) {
  if (!ok) throw new Error("FAIL: " + label);
}
function key(r) {
  assert(K.every(f => typeof r[f] === "string" && r[f].length > 0), "KEY");
  return JSON.stringify(K.map(f => r[f]));
}
function row(document, item, amountMinor, extra = {}) {
  return {
    source: "LAB_A", client: "100", company: "C100",
    fiscalYear: "2026", document, item, currency: "VND",
    amountMinor, ...extra
  };
}
const k1 = row("D100", "001", 100000);
const k2 = row("D100", "002", 60000);
const k3 = row("D101", "001", 40000);
const k4 = row("D100", "001", 70000, {company: "C200"});
const k5 = row("D100", "001", 90000, {source: "LAB_B"});
const k6 = row("D200", "001", 5000, {currency: "USD"});
const k7 = row("D100", "001", 30000, {fiscalYear: "2025"});
const k8 = row("D100", "001", 20000, {client: "200"});
const k9 = row("D102", "001", 50000);
const baseline = [k1, k2, k3, k4, k5, k6, k7, k8];
const fields = r => Object.fromEntries(K.map(f => [f, r[f]]));
const after = (id, r, version, amount = r.amountMinor) => ({
  eventId: id, version, mode: " ", ...fields(r),
  currency: r.currency, amountMinor: amount
});
const del = (id, r, version) => ({
  eventId: id, version, mode: "D", ...fields(r)
});
const b1 = [
  after("e1", k1, 2, 120000), del("e2", k3, 2),
  after("e3", k9, 1), after("e4", k6, 2, 6500)
];
const b2 = [
  after("e5", k2, 2, 55000), after("e6", k1, 3, 130000),
  del("e7", k9, 2)
];
const b3 = [after("e8", k9, 3, 45000), del("e9", k3, 3)];
const rows = new Map();
const versions = new Map(); // Includes tombstones after deletes.
const seen = new Map();     // eventId -> canonical lab payload.
const audit = [];
function validState(r) {
  assert(["VND", "USD"].includes(r.currency), "CURRENCY");
  assert(Number.isSafeInteger(r.amountMinor), "AMOUNT");
}
for (const r of baseline) {
  const k = key(r);
  validState(r);
  assert(!rows.has(k), "BASELINE_DUPLICATE_KEY");
  rows.set(k, clone(r));
  versions.set(k, 1);
}
function signature(e) {
  return JSON.stringify([
    e.mode, e.version, ...K.map(f => e[f]),
    e.currency ?? null, e.amountMinor ?? null
  ]);
}
function apply(e) {
  assert(typeof e.eventId === "string" && e.eventId.length > 0, "EVENT_ID");
  const k = key(e);
  assert(Number.isSafeInteger(e.version) && e.version > 0, "VERSION");
  assert(e.mode === " " || e.mode === "D", "MODE");
  if (e.mode === " ") validState(e);
  else assert(!("currency" in e) && !("amountMinor" in e), "DELETE_SHAPE");
  const sig = signature(e);
  if (seen.has(e.eventId)) {
    assert(seen.get(e.eventId) === sig, "EVENT_ID_CONFLICT");
    audit.push({eventId: e.eventId, result: "DUPLICATE"});
    return "DUPLICATE";
  }
  const old = versions.get(k);
  if (old !== undefined) {
    assert(e.version >= old, "STALE_VERSION");
    assert(e.version !== old, "VERSION_CONFLICT");
  }
  // All validation completes before any mutation.
  if (e.mode === "D") rows.delete(k);
  else rows.set(k, {...fields(e), currency: e.currency, amountMinor: e.amountMinor});
  versions.set(k, e.version);
  seen.set(e.eventId, sig);
  audit.push({eventId: e.eventId, result: "APPLIED", mode: e.mode});
  return "APPLIED";
}
function totals(m = rows) {
  const result = {};
  for (const r of m.values()) {
    const next = (result[r.currency] ?? 0) + r.amountMinor;
    assert(Number.isSafeInteger(next), "TOTAL_OVERFLOW");
    result[r.currency] = next;
  }
  return result;
}
function fingerprint() {
  const ordered = map => [...map.entries()]
    .sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0);
  return JSON.stringify({
    rows: ordered(rows), versions: ordered(versions), seen: ordered(seen)
  });
}
const checkpoints = [];
function checkpoint(phase, count, vnd, usd) {
  assert(rows.size === count, phase + "_COUNT");
  const t = totals();
  assert(t.VND === vnd && t.USD === usd, phase + "_TOTALS");
  checkpoints.push({phase, count: rows.size, VND: t.VND, USD: t.USD});
}
checkpoint("T0", 8, 410000, 5000);
b1.forEach(apply);
checkpoint("B1", 8, 440000, 6500);
b2.forEach(apply);
checkpoint("B2", 7, 395000, 6500);
b3.forEach(apply);
checkpoint("B3", 8, 440000, 6500);
const finalFingerprint = fingerprint();
b1.forEach(e => assert(apply(e) === "DUPLICATE", "REPLAY_B1"));
assert(fingerprint() === finalFingerprint, "REPLAY_CHANGED_STATE");
const badKey = del("bad-key", k1, 4);
delete badKey.item;
const badCurrency = after("bad-currency", k1, 4, 140000);
delete badCurrency.currency;
const negatives = [
  ["P2", after("e10", k1, 2, 120000), "STALE_VERSION"],
  ["P3", after("e11", k9, 1, 50000), "STALE_VERSION"],
  ["P4", {...b1[0], amountMinor: 121000}, "EVENT_ID_CONFLICT"],
  ["P5", badKey, "KEY"],
  ["P6", {...after("bad-mode", k1, 4), mode: "X"}, "MODE"],
  ["P7", badCurrency, "CURRENCY"],
  ["P8", after("e12", k1, 3, 130000), "VERSION_CONFLICT"],
  ["P10", after("e13", k3, 1, 40000), "STALE_VERSION"]
];
const rejected = [];
for (const [test, event, reason] of negatives) {
  const before = fingerprint();
  let caught = "";
  try { apply(event); } catch (error) { caught = error.message; }
  assert(caught === "FAIL: " + reason, test + "_REJECTION");
  assert(fingerprint() === before, test + "_MUTATED_STATE");
  rejected.push({test, reason});
}
assert(apply(b3[0]) === "DUPLICATE", "P9_REPLAY_E8");
assert(fingerprint() === finalFingerprint, "P9_CHANGED_STATE");
// Independent expected snapshot, not derived by replaying the events:
const expected = [
  row("D100", "001", 130000), row("D100", "002", 55000),
  row("D100", "001", 70000, {company: "C200"}),
  row("D100", "001", 90000, {source: "LAB_B"}),
  row("D200", "001", 6500, {currency: "USD"}),
  row("D100", "001", 30000, {fiscalYear: "2025"}),
  row("D100", "001", 20000, {client: "200"}),
  row("D102", "001", 45000)
];
const expectedMap = new Map(expected.map(r => [key(r), r]));
assert(expectedMap.size === expected.length, "EXPECTED_DUPLICATE_KEY");
const missing = [...expectedMap.keys()].filter(k => !rows.has(k));
const extra = [...rows.keys()].filter(k => !expectedMap.has(k));
const changed = [...expectedMap].filter(([k, e]) => {
  const a = rows.get(k);
  return a && (a.currency !== e.currency || a.amountMinor !== e.amountMinor);
}).map(([k]) => k);
assert(!missing.length && !extra.length && !changed.length, "RECONCILIATION");
assert(!rows.has(key(k3)) && versions.get(key(k3)) === 3, "TOMBSTONE");
assert(rows.get(key(k9)).amountMinor === 45000, "RECREATION");
const unique = list => new Set(list).size;
assert(unique(baseline.map(r => r.document)) === 3, "WEAK_KEY_DOCUMENT");
assert(unique(baseline.map(r => JSON.stringify([r.document, r.item]))) === 4,
  "WEAK_KEY_DOCUMENT_ITEM");
assert(unique(baseline.map(key)) === 8, "FULL_KEY");
// Separate arithmetic counterexample: a SUM consumer cannot treat AFTER as deltas.
const naiveAfterSum = 100000 + 120000 + 130000;
const properState = 130000;
const additiveOnce = 100000 + 20000 + 10000;
const additiveReplayed = additiveOnce + 10000;
assert(naiveAfterSum === 350000 && properState === 130000, "AFTER_SUM_TRAP");
assert(additiveOnce === 130000 && additiveReplayed === 140000, "ADDITIVE_REPLAY");
const counts = {
  applied: audit.filter(x => x.result === "APPLIED").length,
  duplicate: audit.filter(x => x.result === "DUPLICATE").length,
  rejected: rejected.length
};
assert(same(counts, {applied: 9, duplicate: 5, rejected: 8}), "COUNTS");
console.log(JSON.stringify({
  result: "PASS", checkpoints, counts, rejected,
  reconciliation: {missing: 0, extra: 0, changed: 0},
  weakKeyUniqueCounts: {document: 3, documentItem: 4, full: 8},
  k1: rows.get(key(k1)).amountMinor,
  k9: rows.get(key(k9)).amountMinor,
  deletedK3: !rows.has(key(k3)),
  naiveAfterSum, properState, additiveOnce, additiveReplayed
}, null, 2));
```
<!-- OFFLINE_ORACLE_END -->

### 8.1. Vì sao thứ tự kiểm tra trong mã quan trọng?

Mã kiểm tra đủ khóa và hình dạng bản ghi trước khi thay đổi trạng thái. Nếu một delete thiếu item bị áp dụng trước rồi mới phát hiện lỗi, một khóa quá rộng có thể bị xóa nhầm.

Danh tính sự kiện được kiểm tra trước version hiện hành. Vì vậy, phát lại e1 sau khi k1 đã lên version 3 vẫn được nhận diện là bản sao hợp lệ của e1, không bị báo như một sự kiện mới đến muộn. Nhưng nếu cùng eventId e1 mang payload khác, mã từ chối ngay vì danh tính không còn nhất quán.

Tombstone không lưu giá trị tiền cũ, chỉ giữ version cuối của khóa đã xóa trong bài. Nếu chỉ xóa khỏi rows và quên versions, một after image cũ có thể làm k3 “sống lại”. Thực tế SAP dùng cơ chế quản lý delta riêng; không tự thêm bảng tombstone vào kiến trúc thật chỉ dựa trên đoạn mã này.

### 8.2. Hạn chế có chủ ý của oracle

- Chỉ có hai mode AFTER và D theo hợp đồng giả lập.
- Không tái hiện protocol ODP, subscription, request, package, retention hay xác nhận xử lý.
- Không kiểm chứng transaction bao trùm cả batch. Mỗi sự kiện được kiểm tra trước khi áp dụng; các ca âm được thử riêng trên trạng thái ổn định.
- Không lưu bền, không phục hồi sau crash, không có xử lý song song.
- Không xử lý đổi khóa. Trong lab, sáu trường khóa là bất biến; thay đổi grain cần bài kiểm khác.
- Không mô phỏng currency conversion, decimal scaling hay tỷ giá.
- Không tuyên bố mọi thay đổi nghiệp vụ đều được provider thực phát ra.
- Không coi việc PASS trong bộ nhớ là chấp thuận kết nối, cấu hình hoặc vận hành.

Những hạn chế này là ranh giới của bằng chứng. Một bộ kiểm thử đúng trong phạm vi nhỏ vẫn hữu ích, miễn không nâng kết luận vượt quá phạm vi đã kiểm.

## 9. Tự đối chiếu kết quả

### 9.1. Các mốc đúng

| Mốc | Dòng hiện hữu | VND, đồng trong lab | USD, cent trong lab |
|---|---:|---:|---:|
| T0 | 8 | 410000 | 5000 |
| B1 | 8 | 440000 | 6500 |
| B2 | 7 | 395000 | 6500 |
| B3 | 8 | 440000 | 6500 |
| Phát lại B1 | 8 | 440000 | 6500 |
| Sau các ca âm và phát lại e8 | 8 | 440000 | 6500 |

Không có cột “tổng tiền tất cả”. Cộng 440000 VND-minor với 6500 USD-minor là phép toán không có ý nghĩa nghiệp vụ nếu chưa có quy tắc chuyển đổi rõ ràng.

Diễn giải độc lập:

- T0 VND = 100000 + 60000 + 40000 + 70000 + 90000 + 30000 + 20000 = 410000.
- B1 VND tăng 20000, giảm 40000, thêm 50000, thành 440000.
- B2 VND giảm 5000, tăng 10000, giảm 50000, thành 395000.
- B3 VND thêm 45000; delete e9 không còn dòng để loại, thành 440000.
- USD chỉ đổi từ 5000 thành 6500 tại e4.

### 9.2. Snapshot cuối theo khóa

| ref | Trạng thái cuối | currency | amountMinor |
|---|---|---|---:|
| k1 | Tồn tại, version 3 | VND | 130000 |
| k2 | Tồn tại, version 2 | VND | 55000 |
| k3 | Không còn dòng, tombstone version 3 | Không có | Không có |
| k4 | Tồn tại, không đổi | VND | 70000 |
| k5 | Tồn tại, không đổi | VND | 90000 |
| k6 | Tồn tại, version 2 | USD | 6500 |
| k7 | Tồn tại, không đổi | VND | 30000 |
| k8 | Tồn tại, không đổi | VND | 20000 |
| k9 | Được tạo lại, version 3 | VND | 45000 |

Tập khóa từng xuất hiện có chín phần tử, nhưng trạng thái cuối chỉ có tám dòng. Số sự kiện delta áp dụng là chín, cũng không phải số dòng hiện hữu. Ba con số đo ba đối tượng khác nhau.

### 9.3. Kết quả của các phép thử bổ sung

| Ca | Kết quả mong đợi | Giải thích |
|---|---|---|
| P1 | Bốn DUPLICATE | Cùng eventId và payload, trạng thái không đổi |
| P2 | STALE_VERSION | k1 đã có version 3 |
| P3 | STALE_VERSION | k9 hiện ở version 3, không được về version 1 |
| P4 | EVENT_ID_CONFLICT | e1 không được mang hai payload khác nhau |
| P5 | KEY | Delete thiếu item không có danh tính đầy đủ |
| P6 | MODE | X không thuộc hợp đồng nguồn lab |
| P7 | CURRENCY | AFTER thiếu một trường bắt buộc |
| P8 | VERSION_CONFLICT | eventId mới nhưng cùng version hiện hành, không có quy tắc chọn |
| P9 | Một DUPLICATE | e8 đã được áp dụng, k9 không tăng thêm dòng |
| P10 | STALE_VERSION | k3 vẫn vắng; ảnh version 1 không vượt được tombstone version 3 |

Kết thúc oracle: **9 APPLIED, 5 DUPLICATE, 8 rejected**. Các rejected không thay đổi rows, versions hoặc seen. Audit duplicate được phép tăng vì đó là nhật ký nhận lại; bằng chứng trạng thái không đổi không có nghĩa không ghi nhật ký.

Kết quả đối chiếu snapshot: **missing = 0, extra = 0, changed = 0**. Bộ đếm khóa phân biệt ở baseline: document = 3; document + item = 4; khóa đầy đủ = 8.

### 9.4. Bẫy cộng ảnh trạng thái

Chỉ xét k1:

- Baseline: 100000.
- e1 AFTER: 120000.
- e6 AFTER: 130000.
- Trạng thái đúng cuối: 130000.
- Cộng nhầm ba ảnh: 350000.
- Nếu có hợp đồng additive tương ứng: 100000 + 20000 + 10000 = 130000.
- Nếu cộng lại additive +10000 lần nữa: 140000.

Bẫy này cho thấy “đã chống trùng khóa” vẫn chưa đủ. Với nguồn after image, đích phải hiểu đó là trạng thái thay thế; với nguồn additive, đích cần quản lý phát lại phù hợp. Không thể áp một thuật toán duy nhất chỉ dựa trên nhãn delta.

## 10. Đối chiếu nguồn–đích phải làm ở nhiều mức

### 10.1. Các tầng đối chiếu trong fixture

| Tầng | Kiểm gì? | Lỗi có thể bắt |
|---|---|---|
| Schema | Khóa đủ, tiền tệ hợp lệ, amount là số nguyên an toàn | Thiếu trường, mất mã, thiếu đơn vị |
| Grain | Một dòng trạng thái cho mỗi K ở snapshot | Mất thành phần khóa hoặc nhân dòng |
| Tập khóa | Expected trừ actual và actual trừ expected | Thiếu dòng, thừa dòng, xóa không đến |
| Giá trị | So currency và amount tại từng K | Sai ghi đè, sai số tiền, đổi đơn vị |
| Tổng nhóm | Tổng theo currency, có thể tách thêm source/company | Sai lệch tổng và sai phạm vi |
| Chuyển trạng thái | So các mốc trước/sau batch | Khoanh vùng batch gây sai |
| Phát lại | Áp dụng lại đúng đầu vào đã nhận | Cộng lặp, lùi phiên bản, hồi sinh dòng cũ |

Tổng chỉ là một tầng. Hai lỗi trái dấu có thể triệt tiêu. Ví dụ thiếu một dòng VND 70000 và thừa một dòng VND 70000 vẫn cho tổng VND đúng. Tập khóa và so giá trị mới phát hiện được.

### 10.2. Điểm cắt dữ liệu cần thống nhất

Snapshot nguồn và trạng thái đích cần đại diện cùng phạm vi và cùng mốc. Nếu một bên đã gồm e8 còn bên kia mới đến B2, chênh 45000 là độ lệch mốc trong lab, chưa đủ để kết luận mất delta.

Trong fixture, T0, B1, B2 và B3 là các mốc logic cố định, không phải timestamp thật. Điều này loại bỏ nhiễu thời gian để tập trung vào semantics.

Với báo cáo thực, phiếu kiểm chứng cần ghi rõ liệu đang so dữ liệu nguồn đã ổn định, dữ liệu nhận vào hay dữ liệu đã hoàn tất xử lý ở đích. Không đưa ra phép đo độ trễ khi không có thời điểm phát sinh và thời điểm sẵn sàng được xác minh.

### 10.3. Quyền truy cập cũng có thể làm “thiếu dòng”

Một snapshot được cung cấp dưới quyền nhìn khác không nhất thiết bao phủ cùng dữ liệu với pipeline. Trong bài, mọi dòng đều hiển thị và không có cơ chế phân quyền. Vì vậy, kết quả lab không kiểm chứng quyền SAP.

Khi đọc bằng chứng thực do người có thẩm quyền cung cấp, ghi nhận phạm vi được phép xem và các filter. Không yêu cầu tài khoản đặc quyền hoặc dữ liệu không cần thiết chỉ để làm tổng khớp.

## 11. Chẩn đoán bằng bằng chứng thay vì thử cấu hình

| Dấu hiệu trong lab | Giả thuyết cần kiểm tra đầu tiên | Bằng chứng phân biệt |
|---|---|---|
| T0 chỉ còn ba dòng | Dùng document làm khóa | So tám K với ba document |
| k1 thành 350000 | Cộng after image | Lịch sử 100000, 120000, 130000 |
| Sau B1 vẫn còn k3 | Bỏ qua D hoặc delete dùng sai K | e2 chỉ có khóa nhưng hợp lệ |
| k9 cuối là 50000 | Ảnh cũ ghi đè ảnh mới | So version 1 và 3 |
| k9 thay đổi sau khi phát lại B1 | Không nhận diện sự kiện đã xử lý | e3 cũ không được thay ảnh e8 |
| Tổng VND đúng nhưng thiếu k4 | Sai tập khóa được bù bởi lỗi khác | missing/extra khác rỗng |
| USD cao gấp 100 | Nhầm đơn vị nhỏ nhất và đơn vị tiền | Hợp đồng USD cent của lab |
| e9 bị loại như bản sao e2 | Dedup chỉ theo khóa hoặc payload xóa | e2 và e9 là hai eventId/version khác nhau |
| P4 được nhận là duplicate | Không so nội dung khi trùng eventId | Chữ ký e1 mang amount khác |
| P5 làm mất nhiều dòng | Xóa với khóa thiếu hoặc khóa rỗng | Kiểm đủ K trước mutation |

Bảng này không phải chỉ thị sửa pipeline sản xuất. Nó là cách tổ chức chứng cứ để viết một kết luận có thể kiểm lại.

Riêng dấu hiệu k9 thay đổi khi phát lại cần đọc cả chuỗi: một bộ xử lý chỉ áp theo thứ tự đến có thể đặt lại 50000 từ e3, rồi các lượt phát lại khác tiếp tục làm trạng thái dao động. Không dự đoán mọi replay sai sẽ cho cùng một số; kết quả phụ thuộc cách xử lý sai cụ thể.

## 12. Mẫu kết luận kiểm chứng có giới hạn

Dưới đây là kết luận có thể dùng cho chính bài thực hành, không phải biên bản nghiệm thu SAP:

> Đã kiểm chứng mô hình LAB_DOC_STATE_V1 bằng tám dòng baseline, chín sự kiện hợp lệ và các ca phát lại/từ chối được định nghĩa. Với bộ khóa gồm source, client, company, fiscalYear, document và item, trạng thái cuối có tám dòng; tổng riêng VND là 440000 đồng và USD là 6500 cent theo quy ước lab. Đối chiếu snapshot độc lập không có khóa thiếu, khóa thừa hoặc giá trị khác. Phát lại bốn sự kiện B1 và e8 không thay đổi trạng thái. Tám ca âm bị từ chối mà không thay đổi dữ liệu hoặc con trỏ phiên bản của mô hình.
>
> Chưa kiểm chứng bất kỳ DataSource, CDC mapping, subscription, DTP, ADSO hay phân quyền SAP thật nào. eventId và version là dữ liệu giả lập, không phải hợp đồng metadata SAP. Cần hồ sơ provider đúng release và một kế hoạch kiểm chứng được phê duyệt riêng trước mọi kết luận về nguồn thực.

Một hồ sơ kiểm chứng đủ dùng nên đính kèm:

- Danh tính đối tượng, release, phạm vi và tài liệu áp dụng.
- Grain bằng câu, khóa công bố và khóa đích, cùng bằng chứng ánh xạ không mất thông tin.
- Semantics delta, dạng ảnh, xóa, thứ tự và giới hạn phục hồi.
- Baseline/snapshot có cùng phạm vi và điểm cắt, cùng các phép đối chiếu.
- Kết quả ca tạo, sửa, xóa, lặp, xung đột và đến muộn trong phạm vi được phép.
- Những nội dung còn chưa xác minh, ai cần cung cấp bằng chứng và điều kiện để kết luận.

Không có bằng chứng không đồng nghĩa cơ chế sai. Nhưng không có bằng chứng cũng không được đổi thành chữ PASS.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chốt khóa document hoặc document + item | Bỏ namespace làm tám K còn ba/bốn tổ hợp, ghi đè dòng hợp lệ | Viết grain trước; so đủ sáu thành phần K ở cả trước/sau ánh xạ; không thêm số thứ tự tải để che lỗi |
| Cộng mọi AFTER vào số đang có | Nhầm trạng thái với biến động; k1 thành 350000 thay vì 130000 | Ghi rõ hợp đồng ảnh và phép cập nhật; thử số cũ 100000, mới 120000/130000 trước khi chọn quy tắc |
| Điền amount=0 cho delete key-only rồi xử lý như AFTER | Không hiểu hình dạng D; giữ dòng zero thay vì xóa | Xác nhận D theo hợp đồng; kiểm đủ K và xóa đúng K trong lab, không yêu cầu trường tiền vốn không được gửi |
| Bỏ qua mọi sự kiện cùng K hoặc cùng amount | Gộp sửa đổi hợp lệ như e2/e9 hoặc sự kiện mới cùng giá trị | Tách K với eventId; cùng eventId phải cùng chữ ký, còn eventId mới vẫn kiểm version/hợp đồng |
| Chấp nhận ảnh đến cuối bất kể cũ/mới | Ảnh cũ ghi đè trạng thái mới hoặc hồi sinh khóa đã xóa | Trong lab kiểm version/tombstone trước mutation; ngoài lab yêu cầu bằng chứng serialization của provider, không bê thuật toán lab vào SAP |
| Nghiệm thu chỉ vì tổng VND khớp | Lỗi thiếu/thừa cùng 70000 tự bù; không chứng minh đủ K | So missing/extra/changed tại cùng cut, rồi mới dùng tổng theo currency làm lớp kiểm bổ sung |
| Cộng 440000 với 6500 thành “tổng tiền” | Trộn VND đồng và USD cent, làm mất ý nghĩa đơn vị | Giữ hai nhóm; ghi rõ 6500 cent=65,00 USD trong fixture, không áp thang lab cho trường SAP thật |
| Xem delta enabled hoặc PASS oracle là chứng nhận nguồn SAP | Bỏ qua release, mapping, delete, quyền và tính đầy đủ nguồn | Điền bằng chứng vào phiếu provider; đánh CHƯA XÁC MINH phần thiếu, không kích hoạt hoặc đổi cấu hình để thử cho có PASS |

## Bài thực hành

Tám bài dưới đây giữ các câu hỏi cốt lõi của phần thực hành, đi từ grain đến hồ sơ tổng hợp. Dùng giấy hoặc bộ nhớ; không có thao tác SAP. Đáp án riêng nằm trong khối mở rộng.

1. **Grain và khóa.** Đầu vào: tám dòng T0 ở mục 7.2, eventId của B1 và grain mục 3. Đầu ra: một câu grain, danh sách K có thứ tự, số khóa phân biệt khi chỉ dùng document/document+item/đủ K, và hai câu giải thích vì sao eventId không thay K.
2. **Bảng mốc trạng thái.** Đầu vào: T0 và đúng B1, B2, B3 ở mục 7.3, không đưa P1–P10 vào. Đầu ra: bảng bốn mốc gồm số dòng, tổng VND-minor và USD-minor; ghi cách đổi USD cent ra USD và không lập tổng chéo tiền tệ.
3. **Xóa và tạo lại.** Đầu vào: chuỗi e2, e3, e7, e8, e9, snapshot T0. Đầu ra: tập ref hiện hữu cuối, tập ref đã từng bị xóa, tập ref vẫn vắng; ghi version cuối của k3/k9 và giải thích ba tập khác nhau.
4. **Chọn phép toán.** Đầu vào riêng k1 với baseline 100000, AFTER 120000 rồi 130000; đối chiếu giả định additive +20000 rồi +10000. Đầu ra: bốn số gồm trạng thái đúng, tổng AFTER sai, additive một lần và additive khi lặp +10000; kết luận vì sao không thể tráo hai hợp đồng.
5. **Lặp và đầu vào biên.** Đầu vào: trạng thái sau B3 cùng P1–P10 ở mục 7.4, mỗi ca âm thử riêng không nối lỗi thành chuỗi. Đầu ra: bảng mười ca có kết quả/mã từ chối và cột trạng thái có đổi không; phân biệt journal nhận lại với rows/versions/seen.
6. **Rà soát yêu cầu provider.** Đầu vào: đề nghị “CDS delta giống ABR nên phải có X trước AFTER”, chỉ có tên CDS, chưa có release/process. Đầu ra: quyết định chấp nhận/HOLD, bốn nhóm bằng chứng cần yêu cầu và một tiêu chí đúng thay cho yêu cầu áp chung ABR; không truy cập SAP để bổ sung dữ liệu.
7. **Lệch khóa nhưng tổng khớp.** Đầu vào: snapshot cuối chuẩn ở mục 9.2; một bản đích bỏ k4, thêm K hoàn toàn mới cùng VND 70000, mọi dòng khác giữ nguyên. Đầu ra: số dòng/tổng có đổi không, số missing/extra/changed, quyết định nghiệm thu và bằng chứng phải giữ.
8. **Phiếu xác minh tổng hợp.** Đầu vào: toàn bộ kết quả lab, không có metadata, release, mapping hoặc runtime SAP thật. Đầu ra: phiếu một trang với ít nhất sáu nhóm bằng chứng, một đoạn kết luận lab có số liệu và một đoạn CHƯA XÁC MINH đối với SAP; không bịa tên DataSource hoặc bằng chứng đã chạy.

<details>
<summary>Đáp án gợi ý cho tám bài thực hành</summary>

1. Một dòng là trạng thái hiện tại của dòng chứng từ trong nguồn/client/công ty/năm cụ thể; K=[source, client, company, fiscalYear, document, item]. T0 có 3 document, 4 cặp document+item nhưng 8 K. eventId định danh thay đổi chứ không phải trạng thái chứng từ; cùng K có e1/e6 hợp lệ, còn nhận lại e1 không phải chứng từ mới.
2. T0=(8;410000;5000), B1=(8;440000;6500), B2=(7;395000;6500), B3=(8;440000;6500), theo thứ tự số dòng/VND-minor/USD-minor. B1: +20000−40000+50000 VND; B2: −5000+10000−50000; B3: +45000, e9 không giảm thêm. USD từ 50,00 lên 65,00 USD ở e4; mỗi đồng là nhóm riêng.
3. Cuối có {k1,k2,k4,k5,k6,k7,k8,k9}; đã từng xóa {k3,k9}; còn vắng {k3}. k3 giữ tombstone 3, k9 tồn tại version 3 với 45000. Lịch sử đã xóa không đồng nghĩa trạng thái hiện tại vắng: e8 tái tạo k9 sau e7.
4. Đúng=130000; cộng AFTER sai=350000; additive một lần=130000; additive lặp +10000=140000. AFTER mang giá trị mới đầy đủ, additive mang chênh lệch, nên cùng kết quả khi áp đúng không có nghĩa đầu vào có thể tráo đổi.
5. P1=4 DUPLICATE; P2/P3=STALE_VERSION; P4=EVENT_ID_CONFLICT; P5=KEY; P6=MODE; P7=CURRENCY; P8=VERSION_CONFLICT; P9=1 DUPLICATE; P10=STALE_VERSION. Không ca nào đổi rows/versions/seen; P1/P9 thêm journal DUPLICATE. Mỗi ca âm kiểm fingerprint trước/sau; không coi việc nhật ký tăng là tăng trạng thái nghiệp vụ.
6. HOLD yêu cầu áp chung ABR, vì chưa có hợp đồng của provider cụ thể. Cần (a) sản phẩm/release/context và danh tính provider, (b) process/record modes và thứ tự, (c) cơ chế phát thay đổi/xóa cùng phạm vi, (d) ánh xạ K và phép cập nhật đích. Tiêu chí thay thế: tập mode quan sát phải khớp tài liệu đúng provider/release và đích diễn giải đúng từng mode; không bắt mọi CDS có X.
7. Số dòng vẫn 8, VND vẫn 440000, USD vẫn 6500 minor; missing=1 (k4), extra=1 (K mới), changed=0 trên giao tập K. FAIL vì sai danh tính dù tổng bằng nhau. Giữ hai tập K, giá trị 70000, scope/cut và snapshot kỳ vọng; không tự sửa nguồn hoặc nạp lại.
8. Phiếu gồm: danh tính/release/tài liệu; grain/khóa công bố/khóa đích; schema/ánh xạ/currency; delta/ảnh/xóa/thứ tự/giới hạn phục hồi; scope/cut/baseline; kết quả đối chiếu/ca biên; và phần thiếu bằng chứng, trách nhiệm cung cấp. Kết luận lab: 8 dòng cuối, 440000 VND và 6500 USD cent, 9 APPLIED/5 DUPLICATE/8 rejected, missing/extra/changed=0. Kết luận SAP: CHƯA XÁC MINH provider, mapping, quyền, tính đầy đủ và runtime; PASS lab không xác nhận chúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khai báo key của CDS vẫn cần kiểm grain và cardinality sau join?
2. Serialization bảo vệ phép overwrite như thế nào? Vì sao “nhận sau” không tự chứng minh ảnh đó mới hơn?
3. Delete chỉ chứa khóa có phải luôn thiếu dữ liệu? Vì sao thay nó bằng AFTER amount=0 có thể sai?
4. eventId mới, version tăng nhưng amount không đổi có được gọi là duplicate không?
5. CDS có trường thời gian cập nhật nhưng chưa có bằng chứng nhận biết xóa. Có thể đánh delete test PASS không?
6. Sau khi oracle PASS, còn thiếu những lớp bằng chứng nào trước khi nói DataSource SAP thật phù hợp báo cáo?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Cờ key không tự cưỡng chế tính duy nhất của mọi kết quả CDS; join/ánh xạ có thể nhân hoặc mất dòng. Phải kiểm đúng grain và tập khóa thực tế thay vì coi metadata là phép thử duy nhất.
2. Overwrite cần giữ thứ tự thay đổi được hợp đồng nguồn bảo đảm để ảnh cũ không thay ảnh mới. Thứ tự đến có thể khác thứ tự nghiệp vụ khi nhận lại/phục hồi; version lab chỉ là hàng rào mô hình, không chứng minh serialization SAP thật.
3. Không. Theo fixture, D hợp lệ khi đủ K mà không có tiền. Điền 0 rồi ghi đè giữ lại một dòng zero, khác với xóa; ngoài lab phải xác minh hợp đồng provider thay vì giả định.
4. Không. Trong lab, eventId mới và version cao hơn là sự kiện hợp lệ dù tổng không đổi. Duplicate yêu cầu cùng eventId và cùng chữ ký, không phải chỉ cùng amount.
5. Không. Timestamp một mình không mô tả dòng đã biến mất; cần bằng chứng cơ chế nhận biết xóa/phạm vi hoặc phương án snapshot được xác minh. Chưa có bằng chứng phải ghi chưa xác minh, không PASS.
6. Oracle chỉ chứng minh bộ xử lý mô hình theo fixture. Còn danh tính/release provider, schema/ánh xạ, delta/serialization, snapshot nguồn đầy đủ/cùng cut, quyền và runtime/vận hành thật; không tự lấy PASS trong bộ nhớ làm chấp thuận kết nối.

</details>

## Checklist nghiệm thu

- [ ] Phiếu ghi đúng provider, context và release; chỗ chưa có bằng chứng được đánh CHƯA XÁC MINH, không điền tên đoán.
- [ ] Grain bằng câu và K đầy đủ đã tách khỏi metadata key, khóa đích và eventId; mã giữ biểu diễn chuỗi như "001".
- [ ] Ánh xạ giữ đủ thành phần K và currency reference; thử va chạm document/document+item trước khi chốt.
- [ ] Hợp đồng nhận biết thay đổi, dạng ảnh, delete và serialization được ghi riêng; không gán generic delta thành CDC hoặc CDS thành ABR.
- [ ] Baseline và snapshot dùng cùng scope/cut; trạng thái nguồn đầy đủ không được suy từ một tổng khớp.
- [ ] AFTER và D của lab được kiểm shape trước mutation; thiếu item, mode ngoài hợp đồng và AFTER thiếu currency đều bị từ chối.
- [ ] T0/B1/B2/B3 đạt lần lượt 8/8/7/8 dòng; nhóm VND 410000/440000/395000/440000 và USD 5000/6500/6500/6500 minor.
- [ ] Snapshot cuối có k3 vắng/tombstone 3 và k9 tồn tại/version 3; missing/extra/changed đều 0 theo K và giá trị.
- [ ] P1/P9 cho 5 DUPLICATE tổng cộng; tám ca âm cho đúng mã lỗi, fingerprint rows/versions/seen không đổi.
- [ ] Xung đột cùng eventId khác payload và version cũ không bị nhận như sửa đổi hợp lệ; không xóa bớt sự kiện mới chỉ vì amount giống nhau.
- [ ] VND và USD giữ nhóm riêng; 6500 USD-minor được ghi 65,00 USD theo lab, không áp thang này cho cột SAP thực.
- [ ] Kết luận tách PASS lab khỏi SAP chưa xác minh; không có chạy nguồn, đăng ký subscription, sửa annotation/cấu hình, deploy hoặc publish.

## Tài liệu tham khảo

Các tài liệu dưới đây hỗ trợ khái niệm và ranh giới sản phẩm. Fixture, số tiền, eventId/version, tombstone và oracle là thiết kế riêng của bài, không trích từ một hệ thống SAP.

1. [SAP Help — DataSource](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/5ea8f318d3304d6aa633f7757ed92de3.html): vai trò tập trường trong truy cập và trích xuất.
2. [SAP Help — Editing the Field List and Field Properties](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/2ecc32cf53614be7b3eb43b46d83f208.html?version=latest): thuộc tính trường chuyển và key.
3. [SAP Help — CDS View Entity, SELECT, element](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-select-element?locale=en-US&state=PRODUCTION&version=latest): giới hạn của khai báo key đối với tính duy nhất.
4. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): process, record mode, serialization và tương thích đích.
5. [SAP Help — Analytics Annotations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/44ec04bc8de24103b400d261fde99462/c2dd92fb83784c4a87e16e66abeeacbd.html?locale=en-US&state=PRODUCTION&version=2023.latest): generic delta và các annotation liên quan.
6. [SAP Learning — Loading Data Using ABAP CDS Views](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/loading-data-using-abap-cds-views): nguyên lý CDC và mapping.
7. [SAP Learning — Working with ODP Context, CDS view based extraction](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-odp-context-cds-view-based-extraction_f01df9a0-0e79-4d76-be38-d2cfac4dde42): ví dụ mapping và phạm vi bảng làm phát sinh delta.
8. [SAP Help — Transferring Data from SAP Systems via ODP, ABAP CDS Views — BW/4HANA 1.0](https://help.sap.com/docs/SAP_BW4HANA/b3701cd3826440618ef938d74dc93c51/af11a5cb6d2e4d4f90d344f58fa0fb1d.html?locale=en-US): bằng chứng lịch sử về AIM/AIMD; phải đối chiếu tài liệu release thực tế trước khi áp dụng.
9. [SAP Help — Extractor RecordMode](https://help.sap.com/docs/SUPPORT_CONTENT/eim/3361405908.html): đối chiếu mode và cách biểu diễn thay đổi.
10. [SAP Learning — Implementing Delta Loads with ODP_SAP](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/implementing-delta-loads-with-odp-sap): phạm vi tải, initialization và quản lý delta/ODQ.

Khi áp dụng vào dự án, chọn lại phiên bản tài liệu khớp hệ thống. Link có tham số latest không phải cam kết mọi release có cùng khả năng. Bài này không yêu cầu mở SAP Notes có giới hạn truy cập, không xem nội dung chưa được cung cấp và không coi số Note được dẫn gián tiếp là bằng chứng đã đọc.
