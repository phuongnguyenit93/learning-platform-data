# Chọn cấu hình aDSO theo cách ghi và kích hoạt dữ liệu

> **Trọng tâm bài học:** Chọn cấu hình aDSO từ ý nghĩa của dòng nguồn, khóa cập nhật, thời điểm dữ liệu được báo cáo nhìn thấy và nhu cầu truyền tiếp hoặc phục hồi. **Nguyên tắc cốt lõi:** Ghi thành công, activation và compression là những bằng chứng khác nhau; phải đối chiếu đúng tập khóa, thuộc tính và đơn vị tại cùng cut trước khi chấp thuận kết quả.

## Mục tiêu học tập

- Phân biệt bản nhận, hiện trạng theo khóa và đóng góp cộng được bằng số dòng và ý nghĩa số tiền.
- So sánh Standard, ba biến thể Staging, Data Mart và Direct Update theo cách ghi, xử lý và đọc dữ liệu.
- Lập quyết định có điều kiện cho nguồn ảnh sau, ảnh cộng và FULL snapshot mà không suy diễn từ nhãn delta.
- Tính hiện trạng105, bốn nhóm phân tích và tám đóng góp có dấu từ baseline100 của fixture.
- Kiểm chứng replay, thay đổi cost center, xóa dòng âm và sai bù trừ bằng oracle toàn dòng.
- Viết hồ sơ bàn giao tách kết quả lab khỏi metadata, quyền, phụ thuộc và runtime SAP chưa xác nhận.

Một dòng đã được nhận vào BW/4HANA chưa chắc đã là dòng mà báo cáo được phép nhìn thấy. Ngược lại, có cấu hình cho phép truy vấn dữ liệu chưa nén mà vẫn không biến một ảnh sau của chứng từ thành số phát sinh được cộng thêm. Vì vậy, chọn aDSO không bắt đầu từ câu hỏi “loại nào tải nhanh nhất?”, mà từ hợp đồng: **nguồn gửi cái gì, đích phải giữ ý nghĩa nào, thời điểm nào được nhìn thấy và phải chứng minh được việc gì khi có thay đổi?**

Bài học thuộc chương lưu dữ liệu bằng aDSO của SAP Data Analytics. Ta đi từ dữ liệu chứng từ tổng hợp đến một quyết định mô hình, giải thích khác nhau giữa ghi, activation, compression và truy vấn; sau đó dùng phép tính độc lập để bác bỏ những lựa chọn trông hợp lý nhưng làm sai tiền hoặc sai tập chứng từ.

Mọi tên nguồn, chứng từ, request và số liệu bên dưới đều là giả lập. Mã JavaScript chỉ làm việc với mảng trong bộ nhớ, không gọi SAP, không ghi cơ sở dữ liệu, không thay cấu hình và không chứng minh runtime BW/4HANA đã được kiểm thử.

## 1. Chốt bốn câu hỏi trước khi chọn loại aDSO

Người thiết kế cần viết câu trả lời có thể kiểm tra, không chỉ khoanh một tên loại đối tượng.

| Câu hỏi | Câu trả lời dùng được | Câu trả lời chưa đủ |
|---|---|---|
| Một dòng mang ý nghĩa gì? | Ảnh sau đầy đủ của một dòng chứng từ trong đúng hệ nguồn, client, công ty, năm và số dòng | “Dữ liệu invoice” |
| Dòng cũ được xử lý thế nào? | Cùng khóa thì thay trạng thái; xóa được biểu diễn rõ; giữ thứ tự thay đổi | “Có delta” |
| Khi nào báo cáo thấy dữ liệu? | Chỉ sau mốc dữ liệu đã được chấp thuận của lần xử lý | “Khi DTP xanh” |
| Cần truyền tiếp hoặc phục hồi gì? | Truyền biến động đã chuẩn hóa; biết các phụ thuộc đích; giữ bằng chứng đủ thời hạn | “Có log nên an toàn” |

Đối với một tập hiện trạng, `1200` có thể nghĩa là “giá trị mới bằng 1200”. Đối với một tập phát sinh, cùng con số có thể nghĩa là “cộng thêm 1200”. Cả hai đều có thể là dữ liệu hợp lệ, nhưng không thể tráo hợp đồng mà vẫn giữ đúng kết quả. Việc đặt tên trường là `AMOUNT` hoặc đặt phương thức trích xuất là `DELTA` không giải quyết được sự khác biệt đó.

Ta dùng ba danh tính khác nhau trong hồ sơ thiết kế:

- **Danh tính nghiệp vụ K:** nhận diện dòng nào được thay, xóa hoặc đối chiếu.
- **Danh tính thay đổi E:** giúp bài tập phân biệt giao lại cùng một sự kiện với một thay đổi mới.
- **Danh tính lần nhận R:** chỉ ra dữ liệu được đưa vào lần xử lý nào, không biến nó thành nghiệp vụ mới.

Thêm R vào K để hết trùng sẽ tạo một mô hình lưu các lần nhận, không còn là mô hình hiện trạng theo K. Điều đó có thể đúng với kho bản nhận, nhưng sai nếu báo cáo đang cần một dòng hiện hành cho mỗi chứng từ.

## 2. Ba vùng dữ liệu và hai nghĩa của “activate”

Tài liệu SAP giới thiệu ba bảng lõi của aDSO: inbound, active data và change log; bảng được sử dụng thế nào phụ thuộc modeling properties. Luồng thông thường nhận dữ liệu vào inbound, còn Direct Update là ngoại lệ ghi trực tiếp active data. Sự hiện diện của bảng vật lý không có nghĩa mọi cấu hình đều sử dụng đủ cả ba. [SAP Learning: Introducing DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/introducing-datastore-objects-advanced-_c3654f29-5291-4f8c-8d51-113884eeb6a6)

Trong hồ sơ bài tập, nên tách hai động từ vốn đều có thể được giao diện gọi là activate:

1. **Kích hoạt định nghĩa đối tượng:** làm định nghĩa mô hình sẵn sàng theo quy trình phát triển. Đây không phải phép chấp thuận số liệu của một request.
2. **Kích hoạt dữ liệu/request:** xử lý dữ liệu đã nhận theo ngữ nghĩa của loại aDSO. Với Data Mart, thao tác này có ý nghĩa compression; với Standard dùng change log, đó là xử lý hòa hợp thay đổi. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

Một biên bản “đã activate” vì thế phải ghi rõ đối tượng nào, định nghĩa hay dữ liệu, phạm vi request nào và thời điểm dữ liệu được đối chiếu. Trong bài này, khi không nói khác, **activation** là xử lý dữ liệu, không phải thao tác phát triển đối tượng.

Không dùng tên bảng nội bộ làm hợp đồng tích hợp. SAP phân biệt các view phục vụ extraction, reporting và external SQL access; truy cập trực tiếp ba bảng lưu trữ không phải giao diện được hỗ trợ cho ứng dụng bên ngoài. Bài học chỉ bàn logic chọn mô hình, không cung cấp lệnh đọc hoặc ghi bảng nội bộ. [SAP Learning: Use Different Types of DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-different-types-of-datastore-objects-advanced_b1e85c00-78c4-482a-b199-d8a5fd350803)

Sơ đồ sau là đường xét duyệt hồ sơ, không phải process chain được triển khai. Mỗi nhánh phải có bằng chứng riêng; các ứng viên không bắt buộc cùng tồn tại.

```mermaid
flowchart TD
    A["Hồ sơ nguồn: grain, K, ảnh và cut"] --> B{"Đủ hợp đồng và phạm vi?"}
    B -->|Chưa| H["HOLD: ghi bằng chứng còn thiếu"]
    B -->|Đủ| C{"Mục đích lưu trữ?"}
    C -->|Giữ bản nhận| D["Staging: xác minh biến thể và extraction"]
    C -->|Giữ hiện trạng| E["Standard: K và quy tắc cập nhật"]
    C -->|Phân tích cộng| F["Data Mart: đóng góp đúng dimensions"]
    C -->|Ghi active được phép| G["Direct Update: giao diện và kiểm soát ghi"]
    E --> I["Xác minh activation và nhu cầu change log"]
    D --> J["Chốt mốc đọc hợp lệ của đúng biến thể"]
    F --> J
    G --> J
    I --> J
    J --> K["Đối chiếu K, thuộc tính và tiền theo đơn vị"]
    K --> L{"Cùng scope, cut và expected?"}
    L -->|Không| H
    L -->|Có| M["Hồ sơ lựa chọn có điều kiện và giới hạn"]
```

## 3. Các lựa chọn chính: khác nhau ở hợp đồng dữ liệu

Các nhãn dưới đây bám theo tài liệu BW/4HANA và các khóa học SAP được dẫn. Tên nhãn, tổ hợp được phép và giới hạn thực tế phải kiểm tra lại theo đúng release, support package, BW Modeling Tools và trường hợp sử dụng. Đây là bảng quyết định học thuật, không phải một tập checkbox được phép áp dụng tự động lên hệ thống.

### 3.1. Standard: giữ hiện trạng theo khóa và xử lý thay đổi

Standard aDSO có khóa nghiệp vụ do người mô hình định nghĩa; reporting nhìn active data, nên dữ liệu mới cần activation mới xuất hiện ở đó. Thuộc tính không thuộc khóa có thể bị thay; quy tắc cập nhật key figure phải chọn theo hợp đồng ảnh dữ liệu, không mặc định cộng. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Với **Write Change Log**, những thay đổi khi activation được giữ để phục vụ delta tiếp theo. Có change log là điều kiện cần cho rollback request đã activation theo cơ chế tương ứng, không phải lời bảo đảm mọi lần xóa đều độc lập hoặc được phép. Nếu chỉ cần trạng thái đã hợp nhất và không cần luồng delta đó, Standard không dùng change log cũng là một phương án cần đánh giá riêng. [SAP Help: Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html)

**Unique Data Records** không phải nút tự loại trùng: dùng khi các tổ hợp khóa không lặp; nếu khóa đã tồn tại, activation có thể bị hủy với lỗi theo hợp đồng tính duy nhất. [SAP Help: Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html)

Trong bài toán hiện trạng, người xét duyệt cần hỏi thêm: khóa có đủ namespace không; thứ tự thay đổi đã được bảo đảm ở đâu; xóa là bản ghi tường minh hay suy từ một snapshot đầy đủ; đích sau cần giá trị hiện hành hay biến động? Chỉ sau khi trả lời mới có thể quyết định change log có phải yêu cầu của mô hình hay không. Case bên dưới có khóa A/B/C được cập nhật nên không có giả định khóa chỉ xuất hiện một lần; không đề xuất Unique Data Records để chữa replay.

### 3.2. Staging: giữ dữ liệu nhận, không mặc nhiên hòa hợp thành hiện trạng

Staging với **Inbound Queue Only** phù hợp với vai trò giữ các bản dữ liệu đã nhận theo khóa kỹ thuật để cấp cho bước sau. Các phiên bản của cùng nghiệp vụ có thể cùng tồn tại. Đó là bản nhớ của dữ liệu đã thu nhận, không tự bảo đảm rằng mọi phiên bản từng có ở nguồn đều đã được gửi tới BW. [SAP Learning: Using the Staging DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-staging-datastore-object_a30e2276-93ca-4082-9650-28b11d3140df)

Ba biến thể cần phân biệt:

| Biến thể Staging | Điều cần nhớ khi lựa chọn |
|---|---|
| Inbound Queue Only | Không activation; dữ liệu phục vụ luồng nhận/truyền tiếp, không chọn làm tập hiện trạng cho báo cáo |
| Compress Data | Nén theo khóa/ngữ nghĩa tổng hợp, chuyển dữ liệu sang active; delta extraction dựa vào inbound, nên quan hệ với các delta DTP đang hoạt động là ràng buộc phải xét trước compression |
| Reporting-Enabled | Dữ liệu được giữ ở inbound và có active sau activation; reporting nhìn active, còn extraction dựa inbound |

Hai biến thể đầu có giới hạn reporting, không được coi như một aDSO báo cáo hiện trạng thông thường. Reporting-Enabled không có nghĩa extraction tự biến thành delta chênh lệch của hiện trạng. [SAP Help: Staging DataStore Object, phần Load/Activate/Extraction/Reporting](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/cc3c62a85d2e44c49423912c66bf9fe0.html)

Một lý do chọn Reporting-Enabled trong hồ sơ có thể là cần cả bản nhận và một ảnh đã được xử lý để đối chiếu. Nhưng phải viết riêng ngữ nghĩa luồng đi tiếp. Nếu người nhận cuối cần “A tăng 200”, đưa cho họ “ảnh sau A bằng 1200” mà không nói rõ hợp đồng sẽ làm sai kết quả dù báo cáo ở tầng hiện tại đang đúng.

### 3.3. Data Mart: dữ liệu cộng được, không phải hiện trạng overwrite

Data Mart phục vụ phân tích; mọi characteristic tham gia khóa logic. Key figure được tổng hợp, không overwrite như tập hiện trạng. Reporting dùng dữ liệu inbound và active, nên không phải đợi compression chỉ để nhìn thấy dữ liệu đủ điều kiện. Compression không điền change log. [SAP Learning: Using the Data Mart DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-data-mart-datastore-object_d21a87ca-4002-418e-a69b-acb3148565d1)

Đừng diễn giải điều này thành “bất cứ request nào vừa đến cũng lập tức công bố hết”. Tài liệu Data Mart mô tả việc đọc nhất quán theo trạng thái request; cần xét ranh giới hợp lệ của lần đọc. [SAP Help: Data Mart DataStore object](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/9cf20bb96e254f6b9b5bf1c9c1413f35.html)

Trong ví dụ bên dưới, ta chọn key figure tiền có ngữ nghĩa SUM. Một delta tiền có dấu được phép cộng vào tập nền theo hợp đồng; một ảnh sau chứng từ không được đổi tên thành delta cộng thêm. Với key figure MIN/MAX, quy tắc thiết kế lại khác; không áp dụng phép trừ ảnh trước của ví dụ tiền cho mọi chỉ tiêu.

### 3.4. Direct Update và Write Interface không phải cùng một lựa chọn

Direct Update ghi tới active data qua cơ chế được hỗ trợ và vẫn có kiểm tra nhất quán; không phải quyền dùng SQL tùy ý để bỏ qua BW. Tài liệu BW/4HANA nêu cả DTP và API theo trường hợp, khác với một số tài liệu DSO cổ điển cũ. Phải đối chiếu đúng sản phẩm trước khi lấy kết luận “không hỗ trợ DTP” từ kết quả tìm kiếm. [SAP Help: DataStore Object for Direct Update](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/2866849cf2bb4f1aa8367f819a9910d9.html?locale=en-US&state=PRODUCTION&version=latest)

Write Interface-Enabled lại là khả năng đưa dữ liệu theo PUSH vào inbound của các kiểu được hỗ trợ. Không suy từ tên “write” rằng nó ghi thẳng active hoặc bỏ activation. Các tổ hợp với planning/inventory có giới hạn; bài này không thiết lập chúng. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

Trong biên bản lựa chọn, “ứng dụng cần viết kết quả đã duyệt” mới là điểm bắt đầu đánh giá Direct Update; “muốn báo cáo thấy sớm hơn” không đủ. Cần người sở hữu hợp đồng ghi, quyền được duyệt, cơ chế kiểm tra kết quả và xử lý lỗi. Không có bằng chứng đó thì quyết định là chờ, không phải tự chọn đường ghi ít bước nhất.

## 4. Đọc ngữ nghĩa nguồn trước khi chọn cách ghi

SAP phân biệt ảnh sau, ảnh cộng thêm, ảnh trước/đảo và ảnh xóa. Ảnh sau phù hợp với ghi đè trong Standard hoặc Staging có activation thích hợp; dữ liệu cộng thêm phải có quy tắc SUM phù hợp. Nguồn chỉ gửi ảnh sau không được nạp thẳng vào Data Mart như delta cộng thêm. Giữ thứ tự của thay đổi cùng khóa cũng là điều kiện quan trọng đối với overwrite. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Để làm rõ, xét một dòng từ 1000 thành 1200:

| Hợp đồng dữ liệu | Điều nguồn hoặc bước chuẩn hóa đưa ra | Điều người nhận phải hiểu |
|---|---|---|
| Ảnh sau | `1200` | Thay giá trị hiện hành bằng 1200 |
| Chênh lệch cộng | `+200` | Cộng 200 vào giá trị trước đúng cut |
| Cặp đóng góp cũ/mới có dấu | `-1000`, `+1200` | Bỏ đóng góp cũ, thêm đóng góp mới đúng dimensions |
| Full snapshot | Một tập đầy đủ tại một cut | Đối chiếu tập khóa trong cùng phạm vi; không đoán từ một gói thiếu |

Nếu dimension thay đổi từ C10 sang C20, chỉ gửi `+200` cho C20 sẽ không rút 1000 cũ khỏi C10. Một phép tính tổng toàn công ty có thể không nhìn ra sai phân bổ. Do đó, hợp đồng không chỉ gồm số tiền; nó còn gồm khóa, tiền tệ, thuộc tính phân tích và thời điểm hiệu lực của ảnh.

**Snapshot Support** là lựa chọn riêng cho nguồn FULL hiện trạng khi cần nhận ra dòng đã biến mất. Một snapshot thiếu do lọc khác, trang chưa tới hoặc lỗi nguồn không được coi là bằng chứng xóa. Tài liệu SAP yêu cầu nhất quán bộ lọc/phạm vi đầy đủ để tránh đảo sai. [SAP Learning: Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97)

Trong bài tập này có sự kiện xóa tường minh nên không bật hay mô phỏng Snapshot Support. Không được suy rằng “FULL cộng overwrite” tự xóa mọi dòng vắng mặt, hoặc thêm thời điểm tải vào khóa là giải pháp tương đương Snapshot Support. Thêm thời điểm vào khóa thay đổi câu hỏi dữ liệu sang lịch sử snapshot, khác với giữ một hiện trạng.

## 5. Hồ sơ lựa chọn cho một bài toán chứng từ

### 5.1. Yêu cầu và phạm vi giả lập

Nhóm phân tích cần báo cáo hiện trạng các dòng chứng từ ở hai công ty. Nguồn gửi ảnh sau đầy đủ cho dòng thay đổi và một sự kiện xóa tường minh. Báo cáo cần phân bổ theo cost center; một dòng có thể đổi cost center. Tầng phân tích tiền ở phía sau cần biến động cộng được, không nhận ảnh sau mơ hồ.

Quy ước dùng xuyên suốt ví dụ:

| Thành phần | Hợp đồng bài tập |
|---|---|
| Nguồn/client | `LAB_S4` / `100`, chỉ là tên giả |
| Năm | Chuỗi `2026` |
| Công ty | Chuỗi `1000` hoặc `2000` |
| Grain | Một dòng chứng từ theo K |
| K | `source, client, company, year, document, item` |
| Trạng thái | `cc, currency, minor` phụ thuộc K |
| Tiền | VND scale 0; USD scale 2; chỉ dùng số nguyên minor |
| Cut đầu | `100`, hiện trạng đã được cho sẵn, đầy đủ trong phạm vi giả lập |
| Batch mới | Các E có sequence 101–105; một bản giao lại E101 sau cùng |
| Xóa | `DELETE` với K; không dùng amount bằng 0 để ngầm hiểu xóa |
| Đồng thời | Không mô phỏng; một thứ tự tuyến tính duy nhất |

Tất cả mã giữ dạng chuỗi để không mất số 0 đầu. Cost center không thuộc K ở tầng hiện trạng vì ta muốn cùng dòng chuyển từ C10 sang C20. Currency cũng không thuộc K trong hợp đồng này: nguồn phải gửi đầy đủ trạng thái, và thay đổi currency nếu có cần được đối chiếu riêng theo từng đơn vị. Trong hệ thống thật, cách chọn khóa vẫn phải dựa vào định nghĩa nguồn đã xác nhận, không sao chép ví dụ này.

### 5.2. Baseline tại cut 100

Các dòng đều có `source=LAB_S4`, `client=100`, `year=2026`, `item=001`.

| Nhãn | company | document | cc | currency | minor | Số tiền hiển thị |
|---|---|---|---|---|---:|---:|
| A | 1000 | 9001 | C10 | VND | 1000 | 1000 VND |
| B | 1000 | 9002 | C10 | VND | 400 | 400 VND |
| C | 1000 | 9003 | C20 | USD | 20000 | 200,00 USD |
| D | 1000 | 9004 | C10 | VND | -100 | -100 VND |
| E | 2000 | 9001 | C10 | VND | 50 | 50 VND |

Baseline có năm khóa, VND = `1000 + 400 - 100 + 50 = 1350`; USD = `20000 minor`, tức `200,00 USD`. A và E cùng số document nhưng khác company, phải tồn tại độc lập. D là số âm hợp lệ, không phải lỗi cần bỏ trước khi cộng.

### 5.3. Năm thay đổi và một lần giao lại

| eventId | seq | op | Dòng | Trạng thái đầy đủ mới, nếu UPSERT |
|---|---:|---|---|---|
| E101 | 101 | UPSERT | A | cc=C20, currency=VND, minor=1200 |
| E102 | 102 | UPSERT | B | cc=C10, currency=VND, minor=350 |
| E103 | 103 | UPSERT | C | cc=C20, currency=USD, minor=23000 |
| E104 | 104 | DELETE | D | Chỉ K; xóa tường minh |
| E105 | 105 | UPSERT | F mới: company1000/document9005 | cc=C20, currency=VND, minor=300 |
| E101 giao lại | 101 | UPSERT | A | Đúng payload E101, không phải thay đổi mới |

`seq` và `eventId` là hợp đồng riêng của fixture, không phải mô tả TSN, request ID hay record mode thật trong SAP. Ta đưa chúng vào để tính được hậu quả của nhận trùng và mất thứ tự; không tuyên bố BW tự dedup bất cứ message bên ngoài nào có cùng eventId.

### 5.4. Trạng thái kỳ vọng tại cut 105

Đây là oracle độc lập được viết tường minh từ đề, không dùng chính hàm áp dụng thay đổi để sinh expected.

| company | document | item | cc | currency | minor |
|---|---|---|---|---|---:|
| 1000 | 9001 | 001 | C20 | VND | 1200 |
| 1000 | 9002 | 001 | C10 | VND | 350 |
| 1000 | 9003 | 001 | C20 | USD | 23000 |
| 1000 | 9005 | 001 | C20 | VND | 300 |
| 2000 | 9001 | 001 | C10 | VND | 50 |

Kết quả có năm khóa nhưng không phải năm khóa ban đầu: D đã mất, F mới xuất hiện. VND = `1200 + 350 + 300 + 50 = 1900`; USD = `23000 minor`, tức `230,00 USD`. Số dòng bằng nhau không chứng minh tập chứng từ không đổi.

Theo nhóm company/cc/currency, kết quả phải là:

| company | cc | currency | minor |
|---|---|---|---:|
| 1000 | C10 | VND | 350 |
| 1000 | C20 | VND | 1500 |
| 1000 | C20 | USD | 23000 |
| 2000 | C10 | VND | 50 |

Không có dòng “tổng VND + USD”. Không dùng tỷ giá giả để che khác biệt đơn vị. Nếu dự án cần tiền quy đổi, đó là chỉ tiêu khác với hợp đồng nguồn tỷ giá, ngày hiệu lực và làm tròn riêng.

## 6. Vì sao cùng một batch dẫn tới các cách chọn khác nhau

### 6.1. Tầng hiện trạng: ứng viên Standard với change log

Từ yêu cầu ở trên, hồ sơ đề xuất **Standard aDSO, khóa K, dữ liệu ảnh sau được hiểu là thay trạng thái**, và Write Change Log phục vụ nhu cầu delta đã hòa hợp của tầng sau. Đề xuất này chưa phải cấu hình đã triển khai; nó cần được đối chiếu với hợp đồng DataSource, record mode, transformation và release thực tế trong một nhiệm vụ được phép khác.

Lý do chọn không phải “Standard phổ biến”, mà là ba bằng chứng của case:

1. A và B có cùng K nhưng giá trị mới, nên mô hình cần nhận diện thay đổi hiện trạng thay vì thêm một nghiệp vụ độc lập.
2. A đổi cost center; tầng sau cần rút đóng góp cũ khỏi C10 trước khi ghi đóng góp C20.
3. Có xóa D và một đích dùng dữ liệu cộng; cần phân biệt số nhận vào, số hiện hành và số thay đổi truyền tiếp.

Một mốc kiểm tra trước activation của batch mới vẫn có baseline ở tầng reporting Standard trong mô hình khái niệm. Sau khi dữ liệu được xử lý hợp lệ, mới đối chiếu hiện trạng105 với bảng expected. Không ghi “DTP thành công nên hiện trạng105 đã được công bố” khi chưa có bằng chứng activation và đối chiếu tương ứng.

### 6.2. Tầng bản nhận: ứng viên Staging Inbound Queue Only

Nếu yêu cầu đổi thành “giữ lại các payload đã nhận để có thể kiểm tra một lần nguồn gửi gì”, ứng viên là kho bản nhận. Trong ví dụ, sáu lần giao gồm năm sự kiện mới và một lần giao lại. Bản nhận thứ sáu vẫn là một sự kiện nhận đáng ghi nhận trong hồ sơ, nhưng không làm tăng tiền hiện trạng.

Khi giữ cả baseline và batch, không được cộng toàn bộ amount như cùng một tập phát sinh. Baseline và ảnh sau là các hình trạng tại những mốc khác nhau. “Có đủ các bản nhận” cũng chưa trả lời được nguồn có bỏ mất một thay đổi hay không; phải có chứng cứ về scope, cut và tính đầy đủ từ phía hợp đồng nguồn.

Retention của bản nhận phải có mục đích, chủ sở hữu và thời hạn được phép. Corporate memory không đồng nghĩa giữ mọi thông tin vô thời hạn, và quyền xem dữ liệu thô không mặc nhiên bằng quyền xem báo cáo tổng hợp.

### 6.3. Tầng phân tích cộng: ứng viên Data Mart sau khi có hợp đồng phù hợp

Để kiểm tra phép cộng, ta viết các đóng góp có dấu từ cũ sang mới. Đây là biểu diễn toán học của fixture, **không phải bản chụp nội dung change log của SAP**, không cam kết số dòng vật lý hay mã record mode SAP sẽ giống bảng.

| Sự kiện | Đóng góp cũ bị rút | Đóng góp mới được thêm | Hiệu ứng tổng theo đơn vị |
|---|---|---|---|
| E101 A | C10/VND/-1000 | C20/VND/+1200 | VND +200, đồng thời đổi phân bổ |
| E102 B | C10/VND/-400 | C10/VND/+350 | VND -50 |
| E103 C | C20/USD/-20000 minor | C20/USD/+23000 minor | USD +3000 minor |
| E104 D | C10/VND/+100 | Không có | VND +100 vì bỏ một dòng âm |
| E105 F | Không có | C20/VND/+300 | VND +300 |

Có tám đóng góp số học cho năm sự kiện mới. Tổng chênh VND = `200 - 50 + 100 + 300 = 550`; USD = `3000 minor`. `1350 + 550 = 1900 VND`, `20000 + 3000 = 23000 USD minor`. E không đổi nên không tạo đóng góp mới. Bản giao lại E101 không được phát lại cặp đóng góp lần nữa theo hợp đồng fixture.

Với dòng A, nếu chỉ đưa VND +200 vào C20, tổng VND có thể đúng nhưng C10 vẫn mang 1000 cũ, C20 chỉ được thêm 200 thay vì 1200. Đó là lỗi phân bổ, không phải sai số làm tròn. Nếu đưa cả ảnh sau A1200 vào tầng SUM mà không rút1000 cũ, tổng tiền lại tăng sai.

### 6.4. Một phản ví dụ có kết quả hoàn toàn tính được

Giả sử ai đó append các ảnh UPSERT vào baseline và bỏ qua DELETE, rồi nói “query SUM tự xử lý”. Giá trị VND thành `1350 + 1200 + 350 + 300 = 3200`; USD thành `20000 + 23000 = 43000 minor`, tức430,00USD. Đó không phải hiện trạng105. Nếu họ còn cộng bản giao lại A1200, VND thành4400.

Một lỗi tinh vi hơn là lấy đúng hiện trạng105 rồi sửa A từ1200 thành1190 và F từ300 thành310. Tổng VND vẫn1900, tổng USD vẫn230,00; cả hai dòng đều thuộc cùng nhóm1000/C20/VND nên tổng nhóm cũng vẫn1500. Chỉ phép đối chiếu từng K và từng thuộc tính mới phát hiện được hai dòng sai.

Không có một checkbox aDSO nào làm cho hai hợp đồng bất tương thích trở nên tương thích. Chọn loại đúng phải đi cùng cách xử lý đúng và bằng chứng đối soát phù hợp.

## 7. Oracle JavaScript thuần bộ nhớ

Đoạn mã dùng dữ liệu tổng hợp cố định và `node:assert/strict`. Nó không yêu cầu cài package, không có endpoint, credential, API SAP, SQL hoặc thao tác ghi. Có thể đọc tay theo các bảng; nếu thực thi thì toàn bộ dữ liệu chỉ nằm trong tiến trình. Mã cố ý dùng tên hàm miền bài tập, không giả lập một API BW/4HANA.

Những quy ước chặt của oracle là giả định để kiểm chứng bài toán: scope nguồn/client/năm cố định; chỉ hai currency; tiền là safe integer minor; sequence101–105 liên tục; E trùng chỉ được bỏ qua khi toàn bộ payload khớp. Khi hợp đồng khác, phải viết lại đề và expected trước, không lén nới validation để làm ca lỗi trở thành PASS.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const eq = (a, b) => { assert.deepStrictEqual(a, b); checks++; };
const rejects = (fn, code) => {
  assert.throws(fn, e => e instanceof Error && e.message === code);
  checks++;
};
const clone = x => JSON.parse(JSON.stringify(x));
const fail = code => { throw new Error(code); };
const exact = (x, fields) => {
  if (!x || Array.isArray(x) || typeof x !== "object" ||
      Object.keys(x).sort().join("|") !== [...fields].sort().join("|")) {
    fail("FIELDS");
  }
};
const KF = ["source", "client", "company", "year", "document", "item"];
const RF = [...KF, "cc", "currency", "minor"];
const key = r => JSON.stringify(KF.map(k => r[k]));
const validateKey = r => {
  for (const k of KF) if (typeof r[k] !== "string") fail("KEY_TYPE");
  if (r.source !== "LAB_S4" || r.client !== "100" || r.year !== "2026" ||
      !["1000", "2000"].includes(r.company) ||
      !/^\d{4}$/.test(r.document) || !/^\d{3}$/.test(r.item)) fail("SCOPE");
};
const validateRow = r => {
  exact(r, RF);
  validateKey(r);
  if (!["C10", "C20"].includes(r.cc)) fail("CC");
  if (!["VND", "USD"].includes(r.currency)) fail("CURRENCY");
  if (!Number.isSafeInteger(r.minor)) fail("MINOR");
};
const row = (company, document, cc, currency, minor) => ({
  source: "LAB_S4", client: "100", company, year: "2026",
  document, item: "001", cc, currency, minor
});
const baseline = [
  row("1000", "9001", "C10", "VND", 1000),
  row("1000", "9002", "C10", "VND", 400),
  row("1000", "9003", "C20", "USD", 20000),
  row("1000", "9004", "C10", "VND", -100),
  row("2000", "9001", "C10", "VND", 50)
];
// Expected viết độc lập từ đề, không gọi hàm applyBatch để sinh.
const expected = [
  row("1000", "9001", "C20", "VND", 1200),
  row("1000", "9002", "C10", "VND", 350),
  row("1000", "9003", "C20", "USD", 23000),
  row("1000", "9005", "C20", "VND", 300),
  row("2000", "9001", "C10", "VND", 50)
];
const up = (seq, data) => ({ eventId: "E" + seq, seq, op: "UPSERT", data });
const deletedKey = {
  source: "LAB_S4", client: "100", company: "1000",
  year: "2026", document: "9004", item: "001"
};
const events = [
  up(101, row("1000", "9001", "C20", "VND", 1200)),
  up(102, row("1000", "9002", "C10", "VND", 350)),
  up(103, row("1000", "9003", "C20", "USD", 23000)),
  { eventId: "E104", seq: 104, op: "DELETE", data: deletedKey },
  up(105, row("1000", "9005", "C20", "VND", 300))
];
const deliveries = [...clone(events), clone(events[0])];
const uniqueSnapshot = rows => {
  const seen = new Set();
  for (const r of rows) {
    validateRow(r);
    const k = key(r);
    if (seen.has(k)) fail("DUP_KEY");
    seen.add(k);
  }
};
const canonicalEvent = e => JSON.stringify([
  e.eventId, e.seq, e.op,
  ...(e.op === "UPSERT" ? RF : KF).map(k => e.data[k])
]);
const normalizeDeliveries = input => {
  const seen = new Map(), unique = [];
  for (const e of input) {
    exact(e, ["eventId", "seq", "op", "data"]);
    if (!Number.isSafeInteger(e.seq) || e.eventId !== "E" + e.seq) fail("EVENT_ID");
    if (e.op === "UPSERT") validateRow(e.data);
    else if (e.op === "DELETE") {
      exact(e.data, KF); validateKey(e.data);
    } else fail("OP");
    const payload = canonicalEvent(e);
    if (seen.has(e.eventId)) {
      if (seen.get(e.eventId) !== payload) fail("EVENT_CONFLICT");
      continue;
    }
    if (e.seq !== 101 + unique.length) fail("SEQUENCE");
    seen.set(e.eventId, payload);
    unique.push(clone(e));
  }
  if (unique.length !== 5 || unique.at(-1).seq !== 105) fail("BOUNDARY");
  return unique;
};
const signature = rows => {
  uniqueSnapshot(rows);
  return rows.map(r => JSON.stringify(RF.map(f => r[f]))).sort();
};
const sum = rows => {
  const result = { VND: 0, USD: 0 };
  for (const r of rows) {
    result[r.currency] += r.minor;
    if (!Number.isSafeInteger(result[r.currency])) fail("SUM_RANGE");
  }
  return result;
};
const groups = rows => {
  const m = new Map();
  for (const r of rows) {
    const g = JSON.stringify([r.company, r.cc, r.currency]);
    const n = (m.get(g) || 0) + r.minor;
    if (!Number.isSafeInteger(n)) fail("SUM_RANGE");
    m.set(g, n);
  }
  return [...m].sort((a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0);
};
const applyBatch = (start, input) => {
  uniqueSnapshot(start);
  // Preflight toàn bộ bản giao trước khi thay bản sao của trạng thái.
  const unique = normalizeDeliveries(input);
  const current = new Map(start.map(r => [key(r), clone(r)]));
  const signed = [];
  for (const e of unique) {
    const k = key(e.data), old = current.get(k);
    if (e.op === "DELETE" && !old) fail("DELETE_MISSING");
    if (old) signed.push({ ...clone(old), minor: -old.minor });
    if (e.op === "UPSERT") {
      current.set(k, clone(e.data));
      signed.push(clone(e.data));
    } else current.delete(k);
  }
  return { rows: [...current.values()], signed,
    receipts: input.length, unique: unique.length, replay: input.length - unique.length };
};
const beforeBytes = JSON.stringify(baseline);
const deliveryBytes = JSON.stringify(deliveries);
const out = applyBatch(baseline, deliveries);
eq(baseline.length, 5);
eq(sum(baseline), { VND: 1350, USD: 20000 });
eq(out.receipts, 6);
eq(out.unique, 5);
eq(out.replay, 1);
eq(out.rows.length, 5);
eq(signature(out.rows), signature(expected));
eq(sum(out.rows), { VND: 1900, USD: 23000 });
eq(groups(out.rows), [
  ['["1000","C10","VND"]', 350],
  ['["1000","C20","USD"]', 23000],
  ['["1000","C20","VND"]', 1500],
  ['["2000","C10","VND"]', 50]
]);
eq(out.signed.length, 8);
const expectedSigned = [
  row("1000", "9001", "C10", "VND", -1000),
  row("1000", "9001", "C20", "VND", 1200),
  row("1000", "9002", "C10", "VND", -400),
  row("1000", "9002", "C10", "VND", 350),
  row("1000", "9003", "C20", "USD", -20000),
  row("1000", "9003", "C20", "USD", 23000),
  row("1000", "9004", "C10", "VND", 100),
  row("1000", "9005", "C20", "VND", 300)
];
const contributionSignature = rows => rows
  .map(r => JSON.stringify(RF.map(f => r[f]))).sort();
eq(contributionSignature(out.signed), contributionSignature(expectedSigned));
eq(sum(out.signed), { VND: 550, USD: 3000 });
eq(groups([...baseline, ...out.signed]), groups(expected));
eq(sum([...baseline, ...out.signed]), { VND: 1900, USD: 23000 });
eq(JSON.stringify(baseline), beforeBytes);
eq(JSON.stringify(deliveries), deliveryBytes);
// Nhận trùng không làm phát lại đóng góp theo hợp đồng normalize của bài.
eq(signature(applyBatch(baseline, events).rows), signature(out.rows));
eq(applyBatch(baseline, events).signed, out.signed);
// Append ảnh sau không phải cập nhật hiện trạng.
const wrongAppend = [...baseline, ...events.filter(e => e.op === "UPSERT").map(e => e.data)];
eq(sum(wrongAppend), { VND: 3200, USD: 43000 });
rejects(() => uniqueSnapshot(wrongAppend), "DUP_KEY");
// Sai bù trừ trong cùng nhóm: tổng và tổng nhóm vẫn đúng, từng K sai.
const offset = clone(expected); offset[0].minor -= 10; offset[3].minor += 10;
eq(sum(offset), sum(expected));
eq(groups(offset), groups(expected));
// So nội dung chuẩn hóa, không dựa vào so sánh tham chiếu array.
eq(JSON.stringify(signature(offset)) === JSON.stringify(signature(expected)), false);
// Giữ số dòng/tổng nhưng thay K vẫn không đạt oracle nội dung.
const wrongKey = clone(expected); wrongKey[4].document = "9999";
eq(sum(wrongKey), sum(expected));
eq(JSON.stringify(signature(wrongKey)) === JSON.stringify(signature(expected)), false);
// Hai dòng cùng số document vẫn có K khác nhau nhờ company.
eq(key(baseline[0]) === key(baseline[4]), false);
// Đóng góp cũng cần kiểm tra từng dòng, không chỉ tổng nhóm.
const wrongSigned = clone(expectedSigned);
wrongSigned[1].minor -= 10; wrongSigned[7].minor += 10;
eq(sum(wrongSigned), sum(expectedSigned));
eq(groups(wrongSigned), groups(expectedSigned));
eq(JSON.stringify(contributionSignature(wrongSigned)) ===
   JSON.stringify(contributionSignature(expectedSigned)), false);
// Các ca phá hợp đồng phải bị từ chối, không sửa input để cứu ca.
rejects(() => applyBatch(baseline, events.slice(0, 4)), "BOUNDARY");
rejects(() => applyBatch(baseline, [events[0], ...events.slice(2)]), "SEQUENCE");
rejects(() => applyBatch(baseline, [events[1], events[0], ...events.slice(2)]), "SEQUENCE");
const conflict = clone(deliveries); conflict[5].data.minor = 999;
rejects(() => applyBatch(baseline, conflict), "EVENT_CONFLICT");
const wrongClient = clone(deliveries); wrongClient[0].data.client = "200";
rejects(() => applyBatch(baseline, wrongClient), "SCOPE");
const stringMoney = clone(deliveries); stringMoney[0].data.minor = "1200";
rejects(() => applyBatch(baseline, stringMoney), "MINOR");
const keyNumber = clone(deliveries); keyNumber[0].data.item = 1;
rejects(() => applyBatch(baseline, keyNumber), "KEY_TYPE");
const currency = clone(deliveries); currency[0].data.currency = "EUR";
rejects(() => applyBatch(baseline, currency), "CURRENCY");
const dupBase = [...clone(baseline), clone(baseline[0])];
rejects(() => applyBatch(dupBase, events), "DUP_KEY");
const missingDelete = clone(events); missingDelete[3].data.document = "9999";
rejects(() => applyBatch(baseline, missingDelete), "DELETE_MISSING");
eq(JSON.stringify(baseline), beforeBytes);
eq(JSON.stringify(deliveries), deliveryBytes);
console.log(`PASS ${checks} checks; rows=5; VND=1900; USD_minor=23000; signed=8`);
```

Không dùng phép so sánh `arrayA === arrayB` làm bằng chứng bằng nhau của dữ liệu. Trong mã, kiểm tra có ý nghĩa là `deepStrictEqual` hoặc nội dung chuẩn hóa, chứ không phải sự khác nhau của hai tham chiếu. Đối với đóng góp, `expectedSigned` được viết tường minh từng dòng; ca sai bù trong cùng nhóm chứng minh rằng chỉ COUNT và SUM của đóng góp cũng chưa đủ.

### Đọc kết quả và giới hạn của oracle

Các cổng nội dung cần xem là: toàn bộ K và thuộc tính hiện trạng khớp expected; nhóm và đơn vị khớp; đóng góp có dấu đưa baseline sang đúng các tổng; bản giao lại không thêm đóng góp; các ca lỗi xác định bị từ chối. Hai kiểm tra trước/sau xác nhận hàm không sửa input trong bài. Đó là thuộc tính của hàm thuần đang xét, không phải bảo đảm transaction, khóa, độ bền, hiệu năng, thứ tự thật hoặc exactly-once của SAP.

Hàm `signature` giữ cả thuộc tính và số tiền, không lấy tổng tiền làm fingerprint duy nhất. `groups` không giữ document/item, nên được dùng làm một lớp đối chiếu bổ sung chứ không làm oracle toàn dòng. Mảng `signed` cố ý có thể lặp K vì đó là đóng góp, không phải snapshot duy nhất; gọi `uniqueSnapshot(signed)` là dùng sai loại dữ liệu.

Không cộng tổng số dòng `baseline + signed` để suy ra số chứng từ hiện hành. Dòng âm, dòng đảo và ảnh sau không phải mỗi dòng là một chứng từ mới. Nếu cần chỉ tiêu đếm chứng từ, phải có hợp đồng đếm theo tập K hiện hành hoặc measure được mô hình đúng, không lấy số record vật lý thay thế.

## 8. Đưa kết quả vào ma trận quyết định có điều kiện

Mỗi dòng dưới đây là một trường hợp độc lập. Không cộng các dữ kiện hay giả định rằng mọi ứng viên đều cần tồn tại trong cùng hệ thống.

| Nhu cầu đã xác nhận | Ứng viên cần đánh giá | Điều kiện bác bỏ hoặc giữ lại |
|---|---|---|
| Hiện trạng K nhận ảnh sau, cần truyền biến động đã hòa hợp | Standard với Write Change Log | Chưa biết mode/xóa/thứ tự thì chờ hợp đồng nguồn, không đoán |
| Hiện trạng đã xử lý, không cần nhu cầu change log tương ứng | Standard không change log, nếu phù hợp | Nếu sau đó có yêu cầu rollback hoặc delta phụ thuộc log, phải đánh giá lại |
| Giữ dữ liệu nhận để cấp bước sau, chưa làm báo cáo nghiệp vụ | Staging Inbound Queue Only | Không dùng như một tập current-state chỉ vì thấy đủ số bản nhận |
| Có thể nén dữ liệu bản nhận theo hợp đồng tổng hợp | Staging Compress Data | Chưa xác nhận phụ thuộc delta DTP và khả năng truy lại thì chưa chấp thuận nén |
| Cần giữ inbound và một tập active phục vụ báo cáo | Staging Reporting-Enabled | Luồng đi tiếp vẫn phải hiểu extraction từ inbound, không gọi nhầm net delta |
| Đầu vào đã là đóng góp cộng đúng dimensions và đơn vị | Data Mart | Ảnh sau trực tiếp, xóa theo khóa hoặc overwrite là bằng chứng chống lại lựa chọn này |
| Ứng dụng được phép cần ghi active qua giao diện hỗ trợ | Direct Update | Thiếu quyền/hợp đồng ghi/kiểm soát lỗi thì HOLD, không thay bằng SQL |

Một quyết định tốt có thể là **không đủ thông tin**. Ví dụ “nguồn hỗ trợ delta” chưa cho biết delta là ảnh sau hay số chênh; “không cần lịch sử” chưa cho biết có đích đang cần change log hay không. Không đánh đồng thiếu bằng chứng với bằng chứng sản phẩm không hỗ trợ.

Nếu chọn nhiều tầng, mỗi tầng phải có lý do riêng. Không phải mọi dự án đều cần Staging, Standard và Data Mart cùng lúc. Trong case minh họa, việc tách tầng là phương tiện giải thích ba hợp đồng khác nhau; không phải khuyến nghị nhân bản toàn bộ dữ liệu ở ba nơi khi chưa đánh giá nhu cầu, chi phí và quyền lưu giữ.

## 9. Activation, compression và phục hồi: phải xét các phụ thuộc

Với **Standard có Write Change Log** theo cơ chế được tài liệu mô tả, việc rollback request đã activation có quan hệ với trình tự request và đích đã nhận dữ liệu. Xóa một request cũ có thể kéo theo xử lý các request mới hơn; quan hệ delta ở các đích cũng phải được giữ nhất quán. Đây không phải lời hứa rollback cho mọi cấu hình aDSO. Với Data Mart đã compression, không còn cùng khả năng xóa riêng request theo thông tin kỹ thuật đã bị gộp. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

Trong phạm vi thiết kế, điều cần đưa ra là hồ sơ phụ thuộc, không phải nút xóa:

| Trường bằng chứng | Vì sao cần có trong hồ sơ |
|---|---|
| Cut nguồn và scope | Biết phiên bản dữ liệu nào đang được sửa hoặc tái dựng |
| Các lần nhận và mốc xử lý dữ liệu | Tách lỗi nhận, lỗi hợp nhất và lỗi tiêu thụ |
| Đích đã tiêu thụ và watermark của từng đích | Tránh chỉ sửa một tầng, để tầng sau giữ số sai |
| Bản nhận/nguồn tái tạo còn được phép dùng | Không hứa rebuild khi dữ liệu cần đã không còn |
| Quy tắc và phiên bản mapping | Giải thích tại sao chạy lại có hoặc không cùng kết quả |
| Người chịu trách nhiệm và quyền được phê duyệt | Không biến nghiên cứu mô hình thành thao tác vận hành tự ý |

Không xem retention change log, retention inbound và retention bằng chứng nghiệp vụ là cùng một thời hạn. Không tự giữ dữ liệu thô vì sợ một ngày cần rollback, cũng không tự dọn dữ liệu mà đích còn cần. Bài này không thay lịch xóa, không rollback và không gửi request thật.

Một kiểm tra mô phỏng trước khi chấp thuận thiết kế là hỏi: nếu A đã đổi sangC20 mà đích phân tích vẫn ở cut100, hồ sơ có chỉ ra được đích đang cũ chứ không kết luận “hai tổng phải khớp ngay” hay không? Đối chiếu khác cut không có cùng ý nghĩa với sai cùng cut. Ta cần hoặc đưa về cùng cut, hoặc mô tả phần biến động chưa truyền, không tự sửa số cho bằng nhau.

## 10. Kiểm chứng lựa chọn mà không nhầm với kiểm thử hệ thống

Ba tầng bằng chứng cần ghi độc lập:

1. **Bằng chứng khả năng theo tài liệu:** release và cơ chế có hỗ trợ loại mô hình đang xem không.
2. **Bằng chứng ngữ nghĩa trên fixture:** với dữ kiện đã nêu, lựa chọn và phép biến đổi có cho đúng K, thuộc tính, tiền, xóa và replay không.
3. **Bằng chứng runtime được phép:** landscape thật có đúng metadata, mode, quyền, dependency, quan sát request và kết quả hay không.

Bài học thực hiện tầng thứ hai và dẫn tài liệu cho tầng thứ nhất; không làm tầng thứ ba. Một oracle PASS không chứng minh nguồn có gửi đầy đủ, không chứng minh khóa nguồn ổn định, không chứng minh dữ liệu không bị lộ và không chứng minh tải cao đạt mục tiêu. Muốn xác nhận các điều đó cần nhiệm vụ và bằng chứng riêng, không thêm một dòng “production-ready” vào biên bản fixture.

Ví dụ bảng kết luận trung thực:

| Hạng mục | Kết luận trong bài |
|---|---|
| Tính tiền/các nhóm trên dữ liệu tổng hợp | Có thể tái tính và đối chiếu tường minh |
| Ảnh sau bị append sai | Oracle có phản ví dụ cụ thể |
| Giao lại E101 trong fixture | Không làm tăng hiện trạng hoặc phát lại đóng góp theo hàm normalize |
| Đầy đủ dữ liệu nguồn thật | Chưa xác nhận |
| Phân quyền/truy xuất SAP thật | Không thử |
| Hiệu năng và khóa đồng thời | Không đo |
| Tổ hợp checkbox/release cụ thể | Cần metadata landscape và tài liệu đúng phiên bản |
| Ghi, activation, compression, rollback thật | Không thực hiện |

## 11. Sản phẩm mẫu: hồ sơ lựa chọn A001-v1

### 11.1. Kịch bản và đầu ra bàn giao

Người lập mô hình nhận đúng baseline100 và sáu bản giao trong mục 5, không có quyền hoặc metadata landscape thật. Người sở hữu báo cáo yêu cầu hiện trạng theo K và phân bổ cost center; người phụ trách tầng phân tích yêu cầu biến động tiền cộng được. Đầu ra là hồ sơ dưới đây cùng các bảng expected ở mục 5.4 và manifest đóng góp ở mục 7, không phải một cấu hình SAP đã được áp dụng.

| Trường hồ sơ | Nội dung đã điền của A001-v1 |
|---|---|
| Phạm vi | LAB_S4/client100/năm2026, company1000 và2000; cut100 đến105; mã giữ dạng chuỗi |
| Grain và khóa | Một hiện trạng dòng chứng từ; K=(source,client,company,year,document,item); cc/currency/minor là trạng thái |
| Hợp đồng nhận | UPSERT mang ảnh sau đầy đủ; DELETE chỉ K; sequence101–105 liên tục; E101 giao lại phải khớp payload |
| Ứng viên hiện trạng | Standard với K và quy tắc thay trạng thái phù hợp; Write Change Log vì đích cần delta đã hòa hợp; chưa xác nhận metadata/release thật |
| Điều kiện nhìn thấy | Reporting Standard dùng active; phải xác minh mốc activation và đối chiếu105, không lấy mốc nhận thay thế |
| Ứng viên bản nhận | Staging Inbound Queue Only chỉ khi có nhu cầu giữ payload và quyền/thời hạn lưu riêng; không dùng SUM bản nhận làm tiền hiện hành |
| Hợp đồng đích cộng | Chỉ đánh giá Data Mart cho baseline cộng đóng góp có dấu đúng dimensions; không chuyển ảnh UPSERT trực tiếp thành số cộng |
| Bằng chứng hiện trạng | Năm K đúng bảng expected105; D vắng, F có; A ở C20 với1200; E company2000 vẫn độc lập |
| Bằng chứng tiền/nhóm | VND1900, USD23000 minor; bốn nhóm tương ứng350/1500/23000/50 theo từng company/cc/currency ở mục5.4 |
| Bằng chứng thay đổi | Sáu receipts, năm unique events, một replay; tám signed contributions đúng từng dòng; delta VND550 và USD3000 minor |
| Ngoại lệ phải chặn | Mất/sai thứ tự, replay xung đột, K/kiểu/đơn vị ngoài hợp đồng, xóa K chưa có; không sửa dữ kiện để cho qua |
| Phụ thuộc phục hồi | Ghi cut từng đích, phiên bản mapping, nguồn tái tạo được phép và người phụ trách trước mọi đánh giá phục hồi |
| Kết luận | Đạt đối chiếu ngữ nghĩa trên fixture; lựa chọn triển khai còn chờ tài liệu đúng release, metadata, quyền và bằng chứng runtime riêng |

Tên người chịu trách nhiệm trong lab là vai trò **người lập mô hình**, **người sở hữu báo cáo** và **người phụ trách đích phân tích**; không giả lập chữ ký phê duyệt thật. Hồ sơ này có thể được rà lại bằng dữ kiện trong bài mà không cần mở một hệ thống SAP.

### 11.2. Vì sao thiết kế này đáp ứng yêu cầu

1. **Tách K khỏi lần nhận:** A và E khác company dù cùng document; E101 nhận lại không tạo thêm một nghiệp vụ. Giữ request ngoài K tránh biến hiện trạng thành lịch sử nhận.
2. **Tách hiện trạng khỏi đóng góp:** ảnh sau1200 thay1000 ở Standard không có cùng nghĩa với cộng1200. Tám signed contributions biểu diễn phép chuyển trạng thái trong lab, không dự đoán số record change log vật lý.
3. **Giữ dimensions cũ khi rút đóng góp:** A phải rút1000 khỏiC10 rồi thêm1200 vàoC20. Chỉ cộng chênh200 ởC20 làm tổng đúng nhưng phân bổ sai.
4. **Định nghĩa điểm đọc thay vì đoán từ trạng thái tải:** kiểm hiện trạng105 sau mốc xử lý tương ứng; không gán một quy tắc activation chung cho cả Standard, Staging và Data Mart.
5. **Giữ quyết định có điều kiện:** không cần Direct Update khi chưa có yêu cầu ghi active được phê duyệt. Không thêm ba tầng lưu trữ chỉ vì sơ đồ có ba loại; mỗi tầng phải có nhu cầu và chính sách lưu riêng.

### 11.3. Nhánh ngoại lệ và tiêu chí nghiệm thu

Nếu thiếu E104 hoặc payload E101 giao lại đổi thành999, hồ sơ ghi FAIL hợp đồng batch; giữ baseline đầu vào không đổi và không tuyên bố hiện trạng105 đã đạt. Nếu đích phân tích còn cut100, ghi rõ độ lệch cut và biến động chưa truyền thay vì sửa số cho bằng nhau. Nếu nguồn chuyển sang FULL, quay lại cổng tính đầy đủ: dòng vắng trong một tập thiếu, khác filter hoặc thiếu partition không phải bằng chứng xóa cho Snapshot Support. Đây là nhánh đánh giá thiết kế, không phải hành động bật tính năng hoặc chạy lại tải.

| Ca | Given | When | Then |
|---|---|---|---|
| A01 | Baseline100 và sáu bản giao đúng fixture | Áp dụng hợp đồng oracle | Có năm dòng đúng từng K/payload, VND1900 và USD23000 minor |
| A02 | A đổi C10→C20 và1000→1200 | Đối chiếu nhóm105 | C10/VND=350, C20/VND=1500 trong company1000; không chấp nhận phân bổ1350/500 |
| A03 | Hai bản giao E101 giống hệt | Chuẩn hóa deliveries | Receipt vẫn đếm sáu nhưng chỉ năm events và tám đóng góp, không tăng thêm tiền |
| A04 | D=-100 bị DELETE, F=300 được thêm | So tập K và tiền | D vắng/F có; bỏ D làm VND tăng100, không thay xóa bằng một dòng zero |
| A05 | Hai sai tiền A1190/F310 bù nhau | So tổng rồi so toàn dòng | Tổng vẫn đúng nhưng hồ sơ FAIL vì hai payload sai; không chỉ nghiệm thu COUNT/SUM |
| A06 | Chỉ có kết quả lab và tài liệu khái niệm | Viết kết luận lựa chọn | Ghi chưa xác nhận SAP runtime, quyền, release, đồng thời và phục hồi; không tuyên bố đã triển khai |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân/hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Append mọi UPSERT rồi SUM như Data Mart | Nhầm ảnh sau với phát sinh; VND thành3200 thay1900 trước cả replay | Chốt dạng ảnh; đối chiếu hiện trạng theo K hoặc đóng góp có dấu được chứng minh phù hợp, không đổi nhãn ảnh sau thành delta cộng |
| Thêm request vào K để “hết duplicate” | Mỗi lần nhận thành một dòng hiện trạng; cùng nghiệp vụ có nhiều phiên bản bị đếm tiền | Tách K/E/R và giữ namespace company; replay chỉ là lần giao lại khi ID và payload khớp hợp đồng |
| Chỉ gửi+200 khi A chuyển C10→C20 | Tổng VND đúng nhưng C10 thừa1000 và C20 thiếu1000 | Rút đóng góp cũ tại dimensions cũ, thêm đóng góp mới tại dimensions mới; kiểm cả hai nhóm |
| DTP nhận xong là đánh PASS báo cáo Standard | Nhầm receipt với activation và điểm đọc; báo cáo có thể vẫn ở cut cũ | Ghi riêng mốc nhận, mốc xử lý và cut được đối chiếu; áp đúng hành vi của loại aDSO |
| Dùng Unique Data Records làm dedup cho K được cập nhật | Tính duy nhất bị giả định sai; activation có thể lỗi thay vì sửa hiện trạng | Chỉ đánh giá thuộc tính này khi hợp đồng bảo đảm khóa không lặp; case A/B/C không đáp ứng giả định đó |
| Lấy FULL thiếu partition làm bằng chứng dòng bị xóa | Nhầm thiếu dữ liệu với biến mất nghiệp vụ; Snapshot Support có thể phản ánh sai | Xác minh cùng scope/filter/cut và tính đầy đủ; giữ thiếu bằng chứng thay vì kết luận xóa |
| Hứa rollback Data Mart đã compression như Standard có Write Change Log | Thông tin kỹ thuật request đã gộp; không còn cùng khả năng xóa riêng request | Chỉ kết luận theo cấu hình và release có bằng chứng; ghi phụ thuộc đích và nguồn tái tạo được phép, không hứa phục hồi chưa kiểm chứng |

## Bài thực hành

### Bài 1. Bảo vệ khóa

**Đầu vào:** năm dòng baseline100 ở mục5.2. Bỏ company khỏi K và chỉ giữ source/client/year/document/item. Chỉ ra cặp xung đột và viết một câu giải thích vì sao thêm request vào khóa không sửa được yêu cầu hiện trạng. **Đầu ra:** hai K đầy đủ, K rút gọn bị trùng và hai nghiệp vụ hợp lệ đã bị nhập làm một.

### Bài 2. Giải thích thời điểm nhìn thấy

**Đầu vào:** một request đã nhận hợp lệ nhưng chưa activation/compression; không có bằng chứng mới về source completeness. **Đầu ra:** bảng hai dòng Standard/Data Mart nêu vùng đọc reporting và có cần activation để thấy dữ liệu request hay không, kèm một câu về giới hạn kết luận. Không dùng câu “chưa activation thì mọi aDSO đều không nhìn thấy”; phải nói vì sao nhìn thấy chưa chứng minh đủ nghiệp vụ hoặc đúng hợp đồng nguồn.

### Bài 3. Chọn theo loại ảnh

**Đầu vào:** một nguồn gửi ảnh sau1200 thay cho1000; một nguồn khác gửi chênh+200, không đổi dimensions. Người thiết kế muốn dùng cùng quy tắc SUM và cùng Data Mart cho cả hai. **Đầu ra:** hai quyết định có điều kiện, phép tính minh họa và ít nhất ba bằng chứng cần xác nhận. Không trả lời chỉ bằng tên aDSO hoặc khẳng định luồng chênh đã đủ điều kiện triển khai.

### Bài 4. Đối chiếu thay đổi dimension

**Đầu vào:** baseline100, các E102–E105 xử lý đúng, riêng A chỉ chuyển phần chênh+200 vàoC20. **Đầu ra:** hai nhóm1000/C10/VND và1000/C20/VND, độ lệch so expected và phép chứng minh vì sao tổng VND vẫn bằng1900. Đây là ca sai độc lập, không ghép vào ca sai của Bài5.

### Bài 5. Nhìn ra oracle yếu

**Đầu vào:** bảng expected105; tạo riêng hai biến thể (a) A1190/F310; (b) đổi document của E thành9999, giữ mọi giá trị tiền. **Đầu ra:** ma trận đạt/trượt cho `COUNT`, tổng currency, tổng nhóm và so toàn dòng, kèm chỉ rõ loại lỗi ở mỗi biến thể. Không cộng hai ca hoặc ghi chung “tổng đúng nên PASS”.

### Bài 6. Viết quyết định chờ

**Đầu vào:** đề nghị đưa vào vận hành chỉ ghi “Staging reporting-enabled, delta cho tầng sau, giữ đủ log”; không có hồ sơ bổ sung. **Đầu ra:** ít nhất năm câu hỏi về nội dung delta, cut, kiểu ảnh, retention và đích, rồi một kết luận HOLD nêu bằng chứng cần bổ sung. Không đề xuất lệnh cấu hình, kết nối hoặc xóa dữ liệu.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

1. A có K=(LAB_S4,100,1000,2026,9001,001); E có K=(LAB_S4,100,2000,2026,9001,001). Bỏ company khiến cả hai thành(LAB_S4,100,2026,9001,001). Request chỉ phân biệt lần nhận, không phân biệt hai công ty; thêm request còn phá yêu cầu một hiện trạng cho mỗi K.
2. Standard: reporting đọc active, cần activation dữ liệu của request. Data Mart: reporting đọc hợp nhất inbound/active theo ranh giới request nhất quán, không cần compression chỉ để dữ liệu đủ điều kiện được báo cáo thấy. Việc đọc thấy không xác nhận completeness, mapping hoặc quyền nguồn thật.
3. Luồng ảnh sau không được SUM trực tiếp lên nền1000: kết quả2200 sai so1200. Luồng chênh đúng một lần có1000+200=1200 nên là ứng viên đánh giá Data Mart, chưa phải chấp thuận. Cần chứng minh baseline/cut, dimensions/đơn vị, sequence/replay và toàn bộ kiểu ảnh/xóa mà nguồn có thể gửi.
4. C10=1000+350=1350 thay350; C20=200+300=500 thay1500. Hai nhóm lệch+1000/−1000 nên company1000 vẫn1850VND, cộng E50 thành1900VND. Tổng đúng không sửa được phân bổ sai.
5. Cả(a)/(b) đều PASS count5, tổng VND1900/USD23000 minor và bốn tổng nhóm. So toàn dòng FAIL cho cả hai: (a) A/F đúng K nhưng sai tiền bù nhau; (b) E cũ missing và K document9999 extra. Đây là hai loại lỗi khác nhau mà COUNT/SUM không nhận ra.
6. Cần hỏi: delta chứa bản nhận hay biến động hiện trạng; loại ảnh và xóa nào; baseline/cut/scope nào; đích đã tiêu thụ tới đâu; giữ vùng log nào, mục đích và thời hạn được ai cho phép; release/cấu hình nào có bằng chứng. Kết luận HOLD vì “reporting-enabled” không chứng minh net delta và “đủ log” chưa phải hợp đồng retention/phục hồi; chỉ đánh giá lại khi các hồ sơ này có đủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng từ activation có thể nói về hai việc khác nhau ngay cả trước khi so Standard và Data Mart?
2. Change log tồn tại có đồng nghĩa được phép hoặc có thể rollback riêng bất kỳ request đã activation không?
3. Vì sao Unique Data Records không phải cách chữa mọi lần giao trùng của một nguồn cập nhật?
4. Khi nào FULL thiếu một K không đủ chứng minh K đó phải bị xóa trong đánh giá Snapshot Support?
5. Direct Update và Write Interface-Enabled khác nhau ở đích ghi nào? Tên “write” có cho phép dùng SQL tùy ý không?
6. Vì sao tám đóng góp có thể lặp K mà năm dòng current-state không được lặp K? Có thể lấy số đóng góp làm số chứng từ không?
7. Oracle41 checks PASS đã chứng minh những điều gì, và chưa chứng minh những lớp bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Kích hoạt định nghĩa làm đối tượng sẵn sàng theo quy trình phát triển; kích hoạt dữ liệu xử lý các bản đã nhận. Cần ghi rõ đối tượng/request và nghĩa được nói tới, không lấy trạng thái định nghĩa làm kết quả nghiệm thu số liệu.
2. Không. Phải xét đúng Standard với Write Change Log, cách nhóm activation, thứ tự request, các đích đã tiêu thụ và quyền được duyệt. Không chuyển khả năng có điều kiện ấy thành cam kết cho Data Mart đã compression hoặc mọi aDSO.
3. Thuộc tính này dựa vào giả định tổ hợp khóa không lặp; nguồn cập nhật A/B/C vi phạm giả định đó. Giao lại E giống payload là vấn đề danh tính nhận, không được chữa bằng cách giả định nghiệp vụ không bao giờ đổi.
4. Khi chưa chứng minh cùng scope/filter/cut và tính đầy đủ, chẳng hạn thiếu partition hoặc trang chưa đến. Dòng vắng do thiếu dữ liệu khác với nghiệp vụ bị xóa; phải giữ trạng thái thiếu bằng chứng, không tự coi overwrite FULL là xóa.
5. Direct Update có đường ghi active được hỗ trợ; Write Interface PUSH vào inbound cho các kiểu/tổ hợp được hỗ trợ. Không tên nào là quyền bỏ kiểm tra nhất quán hoặc ghi bảng nội bộ tùy ý; vẫn cần đúng release và hợp đồng được phép.
6. Đóng góp là các số hạng chuyển trạng thái nên một K có thể có rút cũ/thêm mới. Snapshot current chỉ một trạng thái mỗi K. Số receipt/event/contribution/current đo các đối tượng khác nhau, không dùng thay nhau để đếm chứng từ.
7. PASS chứng minh các phép biến đổi/bất biến/ca âm đã nêu trên fixture cố định, gồm toàn K/payload, tiền/nhóm và replay. Chưa chứng minh nguồn thật đầy đủ, metadata/mode SAP, quyền, runtime, đồng thời, độ bền, hiệu năng hoặc phục hồi đã được thử.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ phân biệt grain, K nghiệp vụ, E thay đổi và R lần nhận; A/E không bị nhập do cùng document.
- [ ] Dạng ảnh nguồn, xóa, sequence, baseline và cut được ghi rõ, không chỉ dùng nhãn delta.
- [ ] Mỗi ứng viên Standard/Staging/Data Mart/Direct Update có nhu cầu riêng và điều kiện chờ hoặc bác bỏ.
- [ ] Vùng đọc reporting/extraction và ý nghĩa activation/compression áp đúng biến thể, không suy từ mốc DTP nhận xong.
- [ ] Standard được đề xuất có quy tắc hiện trạng và nhu cầu Write Change Log rõ; không dùng Unique Data Records làm dedup cho nguồn cập nhật.
- [ ] Cut105 có năm K đúng payload: A ởC20, D vắng, F có và E company2000 còn độc lập.
- [ ] VND1900 và USD23000 minor giữ riêng; bốn nhóm đúng350/1500/23000/50 theo danh tính nhóm ở mục5.4.
- [ ] Sáu receipts/năm events/một replay/tám đóng góp được giải thích và so đúng từng đóng góp, không chỉ tổng.
- [ ] Phản chứng append3200VND/43000USDminor, sai bù A/F và đổi K đều không được nghiệm thu nhầm.
- [ ] Nhánh FULL yêu cầu đủ scope/filter/cut; thiếu trang/partition không thành bằng chứng xóa cho Snapshot Support.
- [ ] Phục hồi request đã activation chỉ được đánh giá theo cấu hình có bằng chứng, với các phụ thuộc đích và chính sách lưu được phép; không hứa Data Mart sau compression tương đương.
- [ ] Kết luận tách PASS fixture khỏi runtime SAP, quyền, hiệu năng, đồng thời và độ bền chưa kiểm; không chứa tuyên bố đã kết nối, triển khai hoặc vận hành.

## 12. Kết luận

Chọn cấu hình aDSO là chọn hợp đồng dữ liệu, không phải chọn một bảng để chứa hàng. Trong case, bản nhận, hiện trạng và đóng góp cộng được có số dòng và ý nghĩa khác nhau: sáu lần giao, năm sự kiện mới, năm dòng hiện hành và tám đóng góp số học. Chúng không được dùng thay nhau để tính tiền hoặc đếm chứng từ.

Một lựa chọn thuyết phục phải nói được nguồn gửi loại ảnh nào, khóa nào giữ danh tính, mốc nào có ý nghĩa báo cáo, luồng sau đọc hiện trạng hay biến động và bằng chứng nào còn thiếu. Nếu chưa biết một điều trong số đó, kết quả đúng của thiết kế là nêu rõ giới hạn và giữ quyết định có điều kiện, không đoán cấu hình rồi hy vọng activation sẽ tự sửa ngữ nghĩa.

## Tài liệu tham khảo

Các trang SAP Learning giải thích khái niệm; SAP Help cần được chọn đúng version của landscape trước khi áp dụng. Một số trang Help bên dưới nằm trong guide BW/4HANA dùng chung với ngữ cảnh BPC Embedded; bài chỉ sử dụng phần ngữ nghĩa aDSO, không suy ra đã có quyền hoặc đã bật planning. Không dùng tài liệu DSO cổ điển thay cho aDSO BW/4HANA.

1. [Introducing DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/introducing-datastore-objects-advanced-_c3654f29-5291-4f8c-8d51-113884eeb6a6): các vùng lưu trữ và ngoại lệ Direct Update.
2. [Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): khóa, trạng thái active và xử lý ảnh dữ liệu.
3. [Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html): Write Change Log và các lựa chọn liên quan.
4. [Using the Staging DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-staging-datastore-object_a30e2276-93ca-4082-9650-28b11d3140df): lưu bản nhận và vai trò trong data flow.
5. [Staging DataStore Object](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/cc3c62a85d2e44c49423912c66bf9fe0.html): khác biệt Inbound Queue Only, Compress Data, Reporting-Enabled; guide BW/4HANA2023 SPS00/BPC Embedded được chỉ rõ tại trang.
6. [Using the Data Mart DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-data-mart-datastore-object_d21a87ca-4002-418e-a69b-acb3148565d1): key figure tổng hợp và reporting.
7. [Data Mart DataStore object](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/9cf20bb96e254f6b9b5bf1c9c1413f35.html): luồng đọc và trạng thái nhất quán.
8. [DataStore Object for Direct Update](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/2866849cf2bb4f1aa8367f819a9910d9.html?locale=en-US&state=PRODUCTION&version=latest): ghi active và kiểm tra nhất quán; kiểm tra đúng version trước khi áp dụng.
9. [Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): Write Interface và giới hạn tổ hợp.
10. [Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): hợp đồng ảnh sau/ảnh cộng, quy tắc cập nhật và thứ tự.
11. [Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97): snapshot, tính đầy đủ và bộ lọc.
12. [Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): activation, compression và phụ thuộc rollback.
13. [Use Different Types of DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-different-types-of-datastore-objects-advanced_b1e85c00-78c4-482a-b199-d8a5fd350803): phân biệt giao diện được hỗ trợ với bảng vật lý nội bộ.
