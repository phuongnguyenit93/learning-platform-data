# Kiểm tra khả năng dùng ODP theo nguồn và công cụ đích

> **Trọng tâm bài học:** xét duyệt một tuyến ODP bằng tổ hợp nguồn, release, giao diện, consumer và chế độ tải rồi đối chiếu đến đúng tập chứng từ ở đích. **Nguyên tắc cốt lõi:** khả năng đọc được không thay thế bằng chứng hỗ trợ; tổng tiền khớp không thay thế khóa, ngữ nghĩa delta, quyền và khả năng phục hồi đã kiểm chứng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt ODP provider, context, ODQ, subscriber và công cụ dùng kết quả.
- Kiểm tra edition, release, đường giao tiếp và tải ban đầu/delta của một phương án.
- Phân biệt đường SAP-to-SAP được tài liệu hóa với việc một ứng dụng khác gọi trực tiếp ODP-RFC.
- Tính và đối chiếu kết quả initial/delta bằng khóa, số dòng và số tiền có dấu.
- Viết kết luận có điều kiện, hồ sơ bằng chứng và phương án thay thế khi tuyến dự kiến không phù hợp.

Một nhóm dữ liệu nghe rằng “hệ thống SAP có ODP” rồi chọn ngay một connector có nhãn CDC. Kết nối thành công, đọc được vài dòng và tổng tiền trông đúng. Ba quan sát ấy vẫn chưa trả lời được các câu hỏi quan trọng: đường gọi đó có được SAP hỗ trợ không, nguồn có cung cấp loại delta cần dùng không, công cụ đích hiểu delta ấy thế nào, và có thể khôi phục sau gián đoạn mà không mất chứng từ không?

Bài học này dùng ODP để lập và kiểm chứng **một tổ hợp nguồn–giao diện–đích cụ thể**. Số liệu, định danh hệ thống, tên nguồn bắt đầu bằng `ZEDU_` và mã hồ sơ dưới đây là dữ liệu học tập, không phải nội dung chuẩn SAP hay bằng chứng đã chạy trên một hệ thống thật. Không tạo, sửa hoặc xóa chứng từ kế toán thật để tái hiện các ca thử.

## 1. Đơn vị xét duyệt không phải là chữ “ODP”

### 1.1. Từ “có ODP” đến một hợp đồng kiểm chứng

Một phát biểu như “S/4HANA hỗ trợ ODP nên có thể tải mọi dữ liệu sang hồ dữ liệu” đã bỏ qua nhiều điều kiện. Trong hồ sơ triển khai, hãy viết thành một dòng đủ ý:

```text
Nguồn: sản phẩm + edition + release/stack thực tế + client
Provider: context + định danh đối tượng + phiên schema + ngữ nghĩa delta
Đường đọc: giao diện + connection/adapter + phiên bản thành phần liên quan
Đích: sản phẩm + loại đối tượng đích + phiên bản/cấu hình có liên quan
Chế độ: tải đầu / theo dõi thay đổi / hành vi xóa / chạy lại
Phạm vi: quyền + bộ lọc + hạt dữ liệu + tiền tệ + mốc dữ liệu
Bằng chứng: tài liệu áp dụng + kết quả thử + người xác nhận
```

Hai phương án cùng đọc một DataSource nhưng khác công cụ đích không tự động có cùng kết luận. Một phương án dùng remote table không được thừa hưởng toàn bộ khả năng của replication flow, ngay cả khi cùng nằm trong SAP Datasphere. Chuyển từ nguồn on-premise sang Public Edition cũng là thay đổi kiến trúc, không chỉ thay địa chỉ máy chủ.

### 1.2. Năm tầng bằng chứng

| Tầng | Câu hỏi phải trả lời | Bằng chứng có giá trị | Điều không chứng minh được tầng này |
| --- | --- | --- | --- |
| Hỗ trợ sản phẩm | SAP mô tả tổ hợp này trong phạm vi nào? | Tài liệu đúng edition/release, giới hạn và điều kiện | Brochure của connector hoặc tutorial cho release khác |
| Nguồn cụ thể | Đối tượng này có được dùng cho tuyến đó và có delta cần thiết không? | Metadata nguồn, trạng thái phát hành phù hợp, kiểu delta, điều kiện chọn | Nguồn xuất hiện trong màn hình browse |
| Kết nối và quyền | Danh tính dự kiến có gọi đúng đường và đúng phạm vi không? | Connection validation và thử đúng tài khoản, log được phép đọc | Thử bằng một tài khoản quản trị toàn quyền |
| Hành vi dữ liệu | Đích nhận đủ và hiểu đúng dữ liệu chưa? | Khóa, số dòng, số tiền, ca insert/update/delete theo hợp đồng | Job có màu xanh hoặc chỉ tổng tiền khớp |
| Vận hành | Có tiếp tục và khôi phục an toàn không? | Ca ngắt/kết nối lại, phát lại có kiểm soát, mốc công bố, cảnh báo | Một lần chạy tốt khi không có thay đổi |

Tài liệu sản phẩm và thử nghiệm không thay thế nhau. Tài liệu giúp xác định tuyến được xem xét; thử nghiệm xác định cách tuyến ấy hoạt động trong cấu hình thực. Ngược lại, một thử nghiệm “đọc được” không hợp thức hóa một cách gọi nằm ngoài phạm vi hỗ trợ.

## 2. Đặt các thành phần ODP đúng vị trí

### 2.1. Provider, context và subscriber

ODP là hạ tầng cung cấp dữ liệu; provider là phía đưa dữ liệu vào cơ chế đó. Context phân loại họ nguồn, chẳng hạn SAPI, ABAP CDS hoặc BW theo phạm vi sản phẩm. Subscriber là phía đăng ký/nhận dữ liệu. ODQ là lớp hàng đợi phục vụ trao đổi và delta trong các kịch bản tương ứng, không phải tên một kho báo cáo nghiệp vụ. Xem [SAP Help: ODP Source System Connection](https://help.sap.com/docs/SUPPORT_CONTENT/bwdabc/3519028830.html?locale=en-US).

Sơ đồ sau là mô hình kiểm chứng cho tuyến ODP trong bài, không có nghĩa mọi đường tích hợp SAP đều đi qua ODQ:

```mermaid
flowchart LR
    A["Chứng từ và đối tượng nguồn"] --> B["Provider và context xác định"]
    B --> C["ODP và hàng đợi liên quan"]
    C --> D["Subscriber của tuyến được hỗ trợ"]
    D --> E["Tiếp nhận và diễn giải delta"]
    E --> F["Bảng hiện trạng ở đích"]
    F --> G["Measure cùng đơn vị và phạm vi"]
    G --> H["Báo cáo được công bố"]
    I["Hồ sơ nguồn và tài liệu"] --> B
    I --> D
    J["Đối chiếu khóa và số tiền"] --> F
    J --> H
```

Nhầm tầng dẫn tới cách xử lý sai. Nếu provider chưa đưa thay đổi vào đường cấp dữ liệu, tăng tốc refresh story không tạo ra thay đổi đó. Nếu đích đã nhận bản ghi nhưng hiểu sai ý nghĩa ảnh delta, chỉnh retention không sửa được phép cộng. Nếu giao diện không phù hợp, đổi tên subscriber không biến nó thành một tuyến được hỗ trợ.

### 2.2. Tải một lần và đăng ký theo dõi thay đổi

Một lần lấy full có thể trả dữ liệu mà không tạo cùng kiểu subscription như một quy trình delta. Khi điều tra, phải giữ đúng queue, subscriber, subscription, request và khoảng chạy liên quan. Tài liệu [Monitoring Delta Queues](https://help.sap.com/docs/SAP_NETWEAVER_731_BW_ABAP/6522d0462aeb4909a79c3462b090ec51/7b5bce89037f4897a69b02ecda028517.html?locale=en-US&version=7.31.30) giải thích các mức theo dõi; nhãn và thao tác cần đối chiếu với phiên bản đang dùng.

Trong hồ sơ nghiệp vụ, bổ sung hai câu:

1. “Tôi đang chứng minh tập dữ liệu ban đầu tại mốc nào?”
2. “Sau mốc đó, thay đổi nào phải đến đích và với độ trễ được chấp nhận là bao nhiêu?”

Không dùng câu “có delta” để thay cho danh sách insert, update, xóa và thay đổi phụ thuộc. Một thay đổi ở text hoặc thuộc tính bổ sung có thể cần kiểm thử riêng so với thay đổi trên dòng chứng từ chính. Không suy ra hỗ trợ chỉ vì biểu đồ cuối cùng dùng cả hai loại dữ liệu.

### 2.3. Hàng đợi không phải bản sao lịch sử vĩnh viễn

Kế hoạch khôi phục của bài phải xác định khoảng gián đoạn tối đa có thể xử lý bằng cơ chế hiện hành và trường hợp cần dựng lại baseline. Không thiết kế theo giả định “để đó bao lâu cũng đọc lại được”. Giá trị retention thực tế, tải nguồn, dung lượng và quy trình hỗ trợ phải do nhóm vận hành xác nhận theo tài liệu phù hợp, không lấy một con số mặc định từ ví dụ khác.

Tương tự, không chép/chỉnh dữ liệu trực tiếp trong hàng đợi để chữa một tổng sai. Cần xác định lỗi ở nguồn, tuyến chuyển, diễn giải delta hay mô hình đích rồi dùng quy trình khắc phục được phê duyệt. Hồ sơ bằng chứng phải cho thấy lỗi đã sửa và tập dữ liệu sau khôi phục khớp, không chỉ cho thấy một request đã kết thúc.

## 3. Kiểm tra giao diện và công cụ đích trước khi chọn chế độ tải

### 3.1. Lưu ý ODP-RFC trong bối cảnh năm 2026

Theo [FAQ ODP của SAP, bản tháng 11/2026](https://d.dam.sap.com/x/mtLbmjf/SAP_Operational_Data_Provisioning__ODP_.pdf), bản vá ODP-RFC ngày 09/06/2026 kiểm tra bên gọi, chặn lời gọi không được phép, không chặn các tuyến SAP-to-SAP hay lựa chọn hợp lệ như ODP OData. Không suy rằng ODP bị cấm toàn bộ hoặc mọi connector đều được hỗ trợ. Với tuyến không phù hợp, đánh giá đường được tài liệu hóa; không tắt kiểm soát hay giả danh bên gọi.

Đây là điểm cần chốt trước khi đầu tư vào xây dựng mapping và lịch chạy. Về quản trị dự án, một tuyến không qua được cổng hỗ trợ không nên được ghi “PASS kỹ thuật, chỉ thiếu quyền”. Hai loại vấn đề ấy có chủ xử lý và lựa chọn khác nhau.

### 3.2. Ma trận sàng lọc theo tổ hợp

Bảng dưới dùng để **chọn nhánh điều tra**, không phải một ma trận chứng nhận mọi release. Các release ở cột nguồn là danh tính của kịch bản học tập hoặc phạm vi tài liệu được dẫn; khi triển khai phải thay bằng thông tin kiểm kê thực.

| Nhánh | Nguồn và release phải ghi | Giao diện/đường đọc | Consumer/đích phải ghi | Mode phải xác minh riêng | Kết luận sàng lọc |
| --- | --- | --- | --- | --- | --- |
| A | Hệ S/4HANA on-premise 2023 trong hồ sơ mẫu; một SAPI DataSource thực sự được phát hành cho ODP | Tuyến ODP SAPI của replication flow được SAP mô tả | SAP Datasphere; connection type và target standard space cụ thể | Initial Only hoặc Initial and Delta theo hướng dẫn SAPI, khả năng extractor và prerequisites; không tự gán Delta Only | Có đường sản phẩm để khảo sát; chưa PASS cho đối tượng hoặc stack thực |
| B | ABAP source được hỗ trợ theo tài liệu BW/4HANA tương ứng | ODP theo context đã xác định | SAP BW/4HANA, source-system type và đích mô hình xác định | Full và delta chỉ trong khả năng của provider, context và quy trình tải BW đã chọn | Kiểm tra cả provider và consumer; không dùng cấu hình BW cũ một cách máy móc |
| C | Cùng nguồn on-premise của A | Công cụ không phải SAP gọi trực tiếp ODP-RFC | Một kho dữ liệu ngoài SAP qua connector tự nhận CDC | Không phê duyệt full/delta cho cách dùng nằm ngoài phạm vi hỗ trợ chỉ từ preview | Không dùng được khả năng kết nối làm căn cứ duyệt; phải đánh giá tuyến hợp lệ khác |
| D | Provider trong hệ có khả năng ODP OData theo tài liệu áp dụng; tham chiếu BW/4HANA 2023 | ODP-based extraction via OData/HTTP | Client OData ngoài ABAP có khả năng tiêu thụ đúng giao thức | Full có paging; delta sau initial chỉ khi provider hỗ trợ và client xử lý đúng trạng thái/ảnh | Một nhánh thay thế để đánh giá, không tự động tương đương A/C |
| E | Public Edition với release cụ thể trong kiểm kê | Chẳng hạn SQL service exposure nếu nguồn/connection hỗ trợ | SAP Datasphere replication flow tương ứng | Kiểm full/delta theo CDS view entity, điều kiện và annotation của tuyến SQL service; không kế thừa mode ODP | Đánh giá như tuyến riêng; không gọi nó là ODP-RFC on-premise |

Với A, [hướng dẫn SAP về ODP SAPI on-premise → Datasphere](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518621673.html) là ví dụ tích cực: các extractor/DataSource đã được phát hành cho ODP có thể được xét trong replication flow theo hướng dẫn. Chính bài hướng dẫn phân biệt Initial Only với Initial and Delta và yêu cầu các điều kiện hệ thống, kết nối và quyền. Việc có hướng dẫn này không chứng minh DataSource do dự án tự chọn đã đáp ứng.

Với B, dùng tài liệu [ODP Source System Connection của SAP](https://help.sap.com/docs/SUPPORT_CONTENT/bwdabc/3519028830.html?locale=en-US) và tài liệu theo release của BW/4HANA để xác định provider/consumer. Không suy rằng mô hình InfoProvider, quy tắc cập nhật hay delta của một nguồn sẽ giống SAPI đang kiểm tra ở A.

### 3.3. Tập chế độ được dùng là giao của nhiều điều kiện

```text
Chế độ khả dụng của phương án
  = khả năng nguồn cụ thể
    giao khả năng giao diện/connection
    giao khả năng consumer/target
    giao điều kiện phiên bản và cấu hình
    giao yêu cầu ngữ nghĩa của báo cáo
```

Trong [ma trận source/target của replication flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html), SAP mô tả các loại I, ID và D, đồng thời yêu cầu cả nguồn lẫn đích hỗ trợ chế độ được chọn. Không lấy danh sách tối đa của toàn sản phẩm để gán cho mọi context. Một màn hình có lựa chọn chế độ cũng chưa chứng minh dữ liệu của đối tượng sẽ có đủ ý nghĩa cho báo cáo.

Ví dụ kết luận đúng: “Nhánh A có cơ sở xem xét Initial and Delta; chỉ chốt sau kiểm tra nguồn SAPI cụ thể, target, prerequisites và ca thay đổi.” Kết luận sai: “Datasphere có Delta Only nên DataSource này không cần initial.” Câu sai đã bỏ qua nguồn, đường và việc báo cáo có cần lịch sử ban đầu hay không.

Với đối tượng không có khóa phù hợp hoặc cấu trúc đặc biệt, xem [SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html). Việc công cụ cho phép cấu hình khóa trong một số trường hợp không làm khóa do người dùng chọn trở nên duy nhất. Phải chứng minh uniqueness, non-null và tính ổn định bằng dữ liệu.

### 3.4. ODP OData và SQL service không phải tên gọi thay thế

[SAP mô tả ODP-based extraction via OData](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/584ff8f21d7e40b1be35b5294cfff194.html) cho các receiver ngoài ABAP; khả năng delta phụ thuộc provider. Không phải mọi OData API nghiệp vụ đều là dịch vụ trích xuất ODP OData. Hồ sơ nhánh D phải kiểm tra SAP Gateway Foundation, phạm vi dịch vụ đã sinh/đăng ký và điều kiện cấp phép áp dụng; tài liệu BW/4HANA nêu Open Hub khi trích xuất BW InfoProviders qua context BW. Cũng không đồng nhất ODP OData với giao diện Cloud Data Integration OData V4 dành cho các tuyến SAP được mô tả riêng.

[Tài liệu sử dụng dịch vụ ODP OData](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/50f4ee6253134d3cafa25b9444f0c5a9.html?locale=en-us) giải thích paging, khởi tạo delta và delta link. Vì vậy, khi đánh giá client, phải thử lấy đủ trang, tiếp tục đúng liên kết và quản lý trạng thái trong đúng ngữ cảnh tài khoản/dịch vụ. Nhận HTTP thành công với trang đầu không đồng nghĩa đã nhận full dataset. Client cũng cần hiểu loại ảnh thay đổi của nguồn; không mặc định mọi payload là một số tiền tăng thêm.

[Tuyến SQL service exposure](https://help.sap.com/docs/abap-cloud/abap-integration-connectivity/creating-replication-flow-for-sql-service-exposure) lại có quy tắc riêng cho CDS view entities và delta replication. Không mang annotation hay cách theo dõi của tuyến đó sang một context ODP rồi kết luận tương đương. Khi đổi tuyến, chạy lại bài toán khóa, quyền, cập nhật và khôi phục, kể cả khi các cột trả về có cùng tên.

## 4. Hồ sơ tiền kiểm cho phương án ODP cụ thể

### 4.1. Tối thiểu phải có những gì?

| Nhóm thông tin | Nội dung phải điền thực tế | Cách phát hiện ghi thiếu |
| --- | --- | --- |
| Danh tính nguồn | System ID, client, sản phẩm, edition, release/stack và mốc kiểm kê | “SAP mới nhất” hoặc chỉ tên host |
| Đối tượng | Context, technical name, phiên schema, khóa và field ngữ nghĩa | Chỉ có tên báo cáo người dùng nhìn thấy |
| Phạm vi hỗ trợ | Tài liệu áp dụng, release, điều kiện, giới hạn, người xác nhận | Link trang tổng quan mà không nêu điều kiện liên quan |
| Kết nối | Loại connection/adapter, phiên thành phần có liên quan, tuyến mạng | Chỉ chứng minh một máy cá nhân truy cập được |
| Danh tính runtime | Tài khoản kỹ thuật, vai trò và phạm vi được duyệt | Dùng tài khoản quản trị nhưng ký cho tài khoản khác |
| Chế độ | Initial, delta; phạm vi insert/update/delete thực sự yêu cầu | Một ô `CDC = Yes` |
| Xử lý đích | Ảnh nguồn được diễn giải thế nào; khóa hiện trạng; lịch sử nếu có | Không trả lời được update là thay thế hay cộng |
| Vận hành | Gián đoạn, checkpoint, phát lại, tái khởi tạo và công bố | Chỉ có cron chạy mỗi 15 phút |
| Đối chiếu | Snapshot/bộ thử, khóa kỳ vọng, số dòng và tổng theo đơn vị | Một ảnh dashboard với tổng tròn |

Các thông tin nhạy cảm như bí mật kết nối không đưa vào bài học, ảnh chụp hay log chia sẻ. Trong hồ sơ dự án, lưu tham chiếu được phân quyền tới bằng chứng, chỉ ghi những thuộc tính cần để người xét duyệt hiểu tuyến.

### 4.2. Bốn cổng ra quyết định

1. **Cổng S — supportability:** tuyến có căn cứ trong tài liệu áp dụng, không dùng suy đoán từ thương hiệu connector.
2. **Cổng P — provider:** nguồn cụ thể đáp ứng đường đọc và loại cập nhật cần dùng.
3. **Cổng C — consumer:** đích nhận, diễn giải và lưu đúng ngữ nghĩa; khóa và schema có thể đối chiếu.
4. **Cổng O — operation:** có bằng chứng chạy tiếp/khôi phục và cơ chế chặn công bố khi không đầy đủ.

Một cổng không có bằng chứng phải ghi `CHƯA_CHỨNG_MINH`, không ghi PASS để “đội triển khai xử lý sau”. Nếu có bằng chứng tuyến ngoài phạm vi hỗ trợ, ghi `KHÔNG_PHÙ_HỢP` cùng phương án cần đánh giá. Nếu chỉ chưa tới mốc thử, ghi rõ `CHƯA_THỬ`, tránh làm người đọc tưởng khả năng bị sản phẩm cấm.

### 4.3. Tách quy tắc dữ liệu khỏi cách chuyển vật lý

Một delta có thể chứa ảnh thay thế, ảnh trước/sau hoặc biến động theo cách nguồn và consumer quy định. Cần đọc metadata và tài liệu tuyến để biết loại nào thực sự được cung cấp. Mẫu kiểm chứng bên dưới chuẩn hóa thành `UPSERT` và `DELETE` **chỉ để tính toán học tập**, không nhận các từ này là mã record mode chuẩn ODP và không đưa mẫu vào hệ thống production.

Chỉ khi ánh xạ từ payload thực tới quy tắc đích đã được chứng minh, nhóm mới ký cổng C. Nếu chưa biết ảnh nguồn là ảnh hiện tại hay biến động, không thể kết luận “cộng hết amount là đúng” hoặc “luôn upsert là đúng”. Cả hai cách đều có thể sai trên một loại delta khác.

## 5. Ví dụ hoàn chỉnh: chứng minh initial, delta và tập chứng từ

### 5.1. Hợp đồng của bộ thử

Dự án học tập `ODP-COMP-01` cần báo cáo giá trị có dấu của các dòng tài liệu trong phạm vi công ty 1000 và 2000. Nhóm khảo sát nhánh A: nguồn on-premise 2023 → tuyến ODP SAPI của SAP Datasphere replication flow → bảng hiện trạng tại một standard space. Tên nguồn giả lập là `ZEDU_DOC_ODP`, không phải cam kết rằng một DataSource mang tên này đã tồn tại hoặc được SAP phát hành. Khi làm thật, phải thay bằng định danh nguồn được kiểm chứng.

Các giả định dữ liệu sau là hợp đồng của fixture, không phải mặc định của SAPI:

- Nguồn thử là một **read model tài liệu giả lập có thể chỉnh sửa**, không phải sổ cái FI pháp lý.
- Mỗi dòng có một khóa bất biến gồm `SourceSystem`, `Client`, `CompanyCode`, `FiscalYear`, `Document`, `Item`.
- `SignedAmount` là số có dấu của một dòng tại thời điểm chụp, đơn vị EUR. Không có phép quy đổi trong bộ thử.
- Bảng đích là hiện trạng theo khóa; lớp tiếp nhận phải chuyển đúng payload thực sang quy tắc hiện trạng đã được xác nhận.
- `S0` và `S1` là hai tập nguồn đã ổn định trong môi trường thử. Chỉ so với snapshot tương ứng, không so đích đang bắt kịp với nguồn đang tiếp tục đổi.
- U12 chỉ được nhận công ty 1000/2000. Không lấy quyền rộng hơn để làm tổng khớp.
- Bằng chứng dùng mốc UTC và batch ID. Mốc quan sát là lúc chụp bộ thử, không mặc định là timestamp commit của mọi dòng.

Hồ sơ kiểm kê mẫu ghi source release là 2023; đó là danh tính kịch bản, **không thay thế** xác nhận stack/prerequisites của hệ thật. Phần fixture có thể kiểm chứng trên giấy; phần kết nối và supportability vẫn cần tài liệu cùng kết quả thực tế.

### 5.2. Snapshot S0 trước tải ban đầu

Mọi dòng có `SourceSystem=S4OP_EDU`, `Client=100`, `FiscalYear=2026`, `Item=001`. R01–R08 là nhãn rút gọn của bài, không dùng riêng nhãn R làm khóa tích hợp.

| Nhãn | CompanyCode | Document | SignedAmount (EUR) | Ý nghĩa trong bộ thử |
| --- | --- | --- | ---: | --- |
| R01 | 1000 | 9000000001 | 100.00 | Dòng dương thông thường |
| R02 | 1000 | 9000000002 | 60.00 | Sẽ có thay đổi giá trị ở S1 |
| R03 | 1000 | 9000000003 | -20.00 | Điều chỉnh âm hợp lệ |
| R04 | 2000 | 9000000001 | 40.00 | Trùng số Document với R01, khác công ty |
| R05 | 2000 | 9000000005 | 25.00 | Thành viên thứ nhất của cặp triệt tiêu |
| R06 | 2000 | 9000000006 | -25.00 | Thành viên thứ hai của cặp triệt tiêu |

Tính độc lập trước khi chạy:

```text
S0:
1000 = 100 + 60 - 20 = 140 EUR, 3 dòng
2000 = 40 + 25 - 25 = 40 EUR, 3 dòng
Toàn phạm vi = 180 EUR, 6 dòng, 6 khóa phân biệt
Tổng dương = 225 EUR; tổng âm = -45 EUR
```

Một bảng đích chỉ giữ `Document + Item` có thể đè R01/R04. Cả hai đều là dòng hợp lệ; không thể loại một dòng như “trùng chứng từ” để chữa kiểm tra uniqueness. Nguồn hệ thống và client cũng phải giữ khi báo cáo có khả năng mở rộng nhiều hệ.

### 5.3. Thay đổi độc lập để hình thành S1

Sau khi baseline S0 đã được xác nhận, môi trường thử tạo các thay đổi sau:

| Mã ca | Thay đổi ở read model thử | Quy tắc hiện trạng kỳ vọng | Tác động tới tổng |
| --- | --- | --- | ---: |
| E1 | R02 đổi từ 60.00 thành 45.00 | Cùng khóa, giá trị cuối là 45.00 | -15.00 EUR |
| E2 | Thêm R07: công ty 1000, Document 9000000007, +50.00 | Thêm một khóa | +50.00 EUR |
| E3 | Thêm R08: công ty 1000, Document 9000000008, -50.00, tham chiếu R07 | Thêm một khóa âm, giữ cả R07/R08 | -50.00 EUR |
| E4 | Xóa vật lý R04 khỏi read model giả lập | Xóa đúng khóa R04 ở bảng hiện trạng | -40.00 EUR |

E3 là một tài liệu bù trừ của dữ liệu học tập; nó **không phải lệnh xóa R07**. E4 chỉ thử hành vi xóa trên bản dữ liệu giả lập được phép xóa. Không suy từ E4 rằng có thể hoặc nên xóa một chứng từ FI đã ghi sổ; nguồn nghiệp vụ thật có thể chỉ cho phép hủy/đảo bằng dòng mới. Nếu nguồn thật không phát sinh hoặc không cung cấp sự kiện xóa này, phải ghi giới hạn và chọn ca phù hợp, không tuyên bố đã nghiệm thu delete.

Snapshot cuối S1 có tập:

```text
R01  100.00
R02   45.00
R03  -20.00
R05   25.00
R06  -25.00
R07   50.00
R08  -50.00
```

Suy ra:

```text
1000: 100 + 45 - 20 + 50 - 50 = 125 EUR, 5 khóa
2000: 25 - 25 = 0 EUR, 2 khóa
Toàn phạm vi: 125 EUR, 7 dòng, 7 khóa phân biệt
Tổng dương: 220 EUR; tổng âm: -95 EUR
Cầu nối: 180 - 15 + 50 - 50 - 40 = 125 EUR
```

Công ty 2000 có tổng bằng 0 nhưng vẫn có hai dòng. Không biến “0 EUR” thành “không có dữ liệu”; chúng có nghĩa khác nhau cho truy vết, đối soát và export.

### 5.4. Diễn giải delta đúng trước khi tính

Ví dụ lớp chuẩn hóa của bộ thử đã được kiểm chứng cho ra bốn thao tác logic sau. Đây không phải payload RFC/OData mẫu và không được dùng thay tài liệu record mode của nguồn:

```text
UPSERT key(R02), amount=45.00
UPSERT key(R07), amount=50.00
UPSERT key(R08), amount=-50.00
DELETE key(R04)
```

Nếu append các amount UPSERT vào tổng cũ và bỏ DELETE, kết quả sai là:

```text
180 + 45 + 50 - 50 = 225 EUR
Sai lệch so S1 = 225 - 125 = +100 EUR
Trong đó: +60 vì giữ cả giá trị R02 cũ; +40 vì không xử lý R04 bị xóa
```

Nhưng không sửa bằng cách trừ tay 100 EUR khỏi KPI. Cần sửa ánh xạ ngữ nghĩa và trạng thái đích rồi chạy lại trong điều kiện có kiểm soát. Chỉ dấu `-50` của R08 cũng không đủ để xếp nó thành DELETE: đó là số tiền âm của một dòng còn tồn tại.

Một ca khác làm mất đồng thời R07 và R08 sẽ vẫn trả 125 EUR. Bảng đó chỉ có năm khóa, thiếu hai chứng từ đối ứng. Đây là lý do tổng có dấu cần đi cùng tập khóa, count, tổng dương/âm và giá trị theo khóa.

### 5.5. Bằng chứng theo đường dữ liệu

Với từng mốc S0/S1, giữ bảng đối chiếu tối thiểu:

| Mức | S0 kỳ vọng | S1 kỳ vọng | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| Phạm vi nguồn | U12; 1000/2000; EUR | Không đổi | Hợp đồng và quyền được duyệt |
| Khóa nguồn | R01–R06 | R01/R02/R03/R05/R06/R07/R08 | Danh sách khóa đầy đủ tại snapshot |
| Tiếp nhận | Nhận đủ baseline | Nhận đủ thay đổi yêu cầu | Batch/request, payload và record mode được phép xem |
| Bảng hiện trạng | 6 dòng; 180 EUR | 7 dòng; 125 EUR | Count vật lý, distinct key, dữ liệu theo khóa |
| Phân nhóm | 1000: 140; 2000: 40 | 1000: 125; 2000: 0 có hai dòng | Tổng từng công ty, không chỉ total |
| Báo cáo/export | Cùng measure/phạm vi S0 | Cùng measure/phạm vi S1 | Bộ lọc, batch công bố và kết quả đọc |

Không bắt mỗi mức phải có cùng số bản ghi vật lý: một update có thể được biểu diễn bởi nhiều ảnh trên đường truyền. Điều phải chứng minh là các ảnh được diễn giải đúng thành bảy khóa hiện trạng của S1. Count bản tin và count dòng hiện trạng là hai chỉ số khác nhau, cần đặt tên rõ.

### 5.6. Lý do thiết kế và nhánh ngoại lệ

- **Chọn khóa đủ công ty và nguồn:** R01/R04 là phản ví dụ cho khóa chỉ gồm số chứng từ.
- **Giữ snapshot cố định:** nếu nguồn đổi tiếp trong khi đối chiếu, không thể quy mọi khác biệt cho ODP.
- **Giữ số âm và cặp triệt tiêu:** tổng đúng có thể che mất chứng từ; R07/R08 phải cùng tồn tại.
- **Tách dữ liệu tiếp nhận khỏi hiện trạng được công bố:** cần bằng chứng chẩn đoán, nhưng dashboard không được cộng lại các ảnh kỹ thuật như giao dịch mới.

Nhánh ngoại lệ: giả sử E4 không được nhận vì tuyến thực tế chưa chứng minh delete. Đích có thể còn R04 và trả 165 EUR. Hồ sơ ghi “chưa hoàn chỉnh theo hợp đồng S1”, chỉ ra khóa R04, không phê duyệt toàn bộ chế độ delta. Nếu nghiệp vụ chấp nhận một tuyến chỉ hỗ trợ các thay đổi khác, phải đổi phạm vi cam kết, tên bộ kiểm thử và thiết kế đồng bộ toàn bộ theo quy trình riêng được xét duyệt; không lặng lẽ giữ nhãn “đủ insert/update/delete”.

### 5.7. Phiếu bàn giao đầu-cuối đã điền

Sản phẩm **ODP-COMP-01-V1** ghép hợp đồng ở mục 5.1, hai bảng snapshot, ánh xạ thao tác logic, bảng bằng chứng và ma trận dưới đây thành một hồ sơ. Các quan sát là **mô phỏng phục vụ nghiệm thu fixture**, không phải log hay kết quả kết nối SAP thực tế. Cột quyết định tách rõ phần tính toán đã chứng minh khỏi cổng S/P/C/O của hệ thống thật.

| Cổng | Given — đầu vào đã chốt | When — kiểm tra | Then — quan sát mô phỏng và quyết định |
| --- | --- | --- | --- |
| G1 — chọn tuyến | Nhánh A, release mẫu 2023 và ZEDU_DOC_ODP; có tài liệu tuyến nhưng chưa có inventory/metadata hệ thật | Xét edition, nguồn, interface, standard space và Initial and Delta | Tuyến có căn cứ để khảo sát; supportability của tổ hợp thật vẫn CHƯA_CHỨNG_MINH, không điền PASS runtime |
| G2 — baseline | S0 đã ổn định, U12 và khóa đầy đủ | Tính hiện trạng rồi đọc báo cáo/export | 6 dòng/6 khóa, 180 EUR, hai công ty 140/40, dương 225/âm -45: PASS đối chiếu fixture S0 |
| G3 — cập nhật | Cùng contract; E1–E4 tạo S1 và mapping ảnh đã được giả định đúng cho fixture | Áp dụng thay thế/thêm/xóa rồi đối chiếu mọi khóa | 7 dòng/7 khóa, R02=45, không R04, có cả R07/R08; 125 EUR, dương 220/âm -95: PASS tính fixture S1, không tự chứng nhận record mode của extractor thật |
| G4 — ngoại lệ delete | Ca riêng không áp dụng E4, còn R04 | Đọc hiện trạng ứng viên S1 | 8 khóa, 165 EUR: FAIL theo contract; không công bố như S1 đầy đủ và không tự xóa tay R04 |
| G4-R — kiểm lại sau sửa | Giữ quan sát G4; sửa mapping hoặc chọn cách đồng bộ được hỗ trợ sau khi chứng minh khả năng nguồn | Chạy lại và bắt kịp đúng S1 | Chỉ khi về 7 khóa và 125 EUR, không R04, mới PASS phần dữ liệu của ca sửa; runtime phải có bằng chứng nguồn/tuyến tương ứng |
| G5 — phục hồi | Ca riêng phát lại S1 vào bảng hiện trạng đã là S1 | Đối chiếu count vật lý, khóa và amount | 14 dòng/7 khóa/250 EUR là FAIL; sau thủ tục phục hồi đúng hợp đồng phải trở lại 7 dòng/7 khóa/125 EUR, không chỉ sửa số total |
| G6 — đọc đúng quyền | U1 chỉ được 1000, cùng snapshot S1 | Đọc và export bằng đúng danh tính | 5 khóa R01/R02/R03/R07/R08, 125 EUR, không R05/R06: PASS fixture quyền; cùng tổng U12 không cho phép mở rộng phạm vi |

**Kết luận mẫu:** nhận bộ tính toán fixture và contract hiện trạng làm đầu vào thiết kế; chưa ký triển khai SAP production. Người phụ trách nền tảng cần xác nhận release/stack và nguồn được phép dùng; người triển khai chứng minh payload và mapping trên tuyến thực; người kiểm thử giữ quan sát/bằng chứng của baseline, từng loại thay đổi, retry và quyền. Chỉ khi các cổng hỗ trợ, provider, consumer và vận hành thực tế đủ bằng chứng mới đề xuất chấp nhận Initial and Delta cho đúng phạm vi. Nhánh C không được duyệt nhờ fixture này; chuyển sang nhánh D hay SQL service phải có phiếu và bộ thử của tuyến mới.

## 6. Thực hành kiểm chứng mà không gây sai trạng thái

### 6.1. Trình tự đề nghị

1. **Chốt danh tính và tuyến.** Điền phiếu nguồn–giao diện–đích; kiểm tra nguồn tài liệu và giới hạn. Nếu cổng S không đạt, dừng nhánh cấu hình ấy.
2. **Lập baseline nhỏ.** Dùng dữ liệu giả lập được phép, số tiền và khóa đã tính độc lập; không thử delete trên chứng từ pháp lý.
3. **Chạy tải đầu theo hướng dẫn của tuyến.** Lưu mốc và kết quả trước khi tạo thay đổi; xác minh đủ S0.
4. **Tạo thay đổi có kiểm soát.** Dùng ma trận E1–E4, lưu cách thao tác và kết quả nguồn; không trộn thêm ca lỗi chưa được ghi.
5. **Theo dõi đúng subscription/request.** Đối chiếu nguồn và đích; không lấy log của một subscriber khác làm bằng chứng cho U12.
6. **Xác minh S1.** Kiểm tra bảy khóa, count, amount theo khóa, tổng dương/âm, nhóm và total.
7. **Thử vận hành.** Gián đoạn/retry/phát lại chỉ trong môi trường thử, theo thao tác được hỗ trợ; không xóa subscription tùy tiện để làm lại cho “sạch”.
8. **Ký đúng phạm vi.** Tách kết quả tính fixture, kết quả chạy thật và phần chưa có bằng chứng.

[Tài liệu Creating a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/25e2bd7a70d44ac5b05e844f9e913471.html) nêu giới hạn như không hỗ trợ input parameters cho replication flows. Nếu nguồn đòi tham số, đừng tự cho rằng một filter ở giao diện cuối thay thế được chúng. Cần xét lại đối tượng hoặc tuyến với người sở hữu nguồn.

### 6.2. Retry và phát lại phải có tiêu chí dữ liệu

Giả sử đường chuyển bị gián đoạn sau khi phía tiếp nhận đã xử lý một phần thay đổi. Không thể kết luận trạng thái cuối chỉ từ việc lần chạy lại báo thành công. Cần biết điểm tiếp tục và phần đã cam kết ở từng phía theo cơ chế được hỗ trợ, rồi đối chiếu hiện trạng cuối.

Tiêu chí học tập:

```text
Given: baseline S0 đã được nghiệm thu, E1–E4 thuộc cùng phạm vi thử.
When: tuyến phục hồi theo quy trình hỗ trợ và bắt kịp snapshot S1.
Then: bảy khóa hiện trạng, 125 EUR, không có khóa trùng,
      R02=45, R04 vắng mặt, R07=50 và R08=-50 đều tồn tại.
```

Nếu phát lại làm append nguyên snapshot S1 vào chính bảng hiện trạng đang có S1, sẽ có 14 dòng vật lý, 7 khóa phân biệt và tổng 250 EUR. Kết quả đó không được mô tả là “delta chỉ chạy hai lần”. Phải xác định loại đối tượng đích và đường replay; với bảng hiện trạng của hợp đồng này, trạng thái cuối sau retry hợp lệ vẫn là bảy khóa và 125 EUR. Với bảng lịch sử sự kiện, count có thể khác nhưng quy tắc chống xử lý lặp và lớp dựng hiện trạng phải được thiết kế riêng.

### 6.3. Thay đổi quyền hoặc bộ lọc là thay đổi hợp đồng

Nếu tài khoản mới chỉ được công ty 1000, tại S1 kỳ vọng là năm khóa và 125 EUR. Tổng vô tình giống total hai công ty vì R05/R06 triệt tiêu, nhưng tập khóa không giống. Không lấy tổng 125 làm bằng chứng quyền không ảnh hưởng.

Khi mở rộng phạm vi, đừng mặc định delta tiếp theo sẽ bổ sung đủ lịch sử cho các công ty mới. Cần đánh giá lại baseline, subscription và thủ tục được hỗ trợ. Tương tự, đổi khóa hoặc schema có thể làm cách tiếp tục cũ không còn đủ. Hồ sơ phải nêu sự kiện nào làm kết quả chứng nhận trước đó hết hiệu lực và cần kiểm thử lại.

### 6.4. Chẩn đoán theo vị trí mất bằng chứng

| Dấu hiệu | Câu hỏi đầu tiên | Bằng chứng tiếp theo | Cách tránh xử lý sai |
| --- | --- | --- | --- |
| Không browse được nguồn | Nguồn đúng context và đáp ứng tuyến chưa? | Metadata/release, điều kiện source/consumer, quyền | Không cấp toàn quyền để bỏ qua cổng hỗ trợ |
| Initial có dữ liệu, delta không thay đổi | Đã tạo đúng thay đổi, đúng phạm vi và subscription chưa? | Trạng thái nguồn, request và log tương ứng | Không kết luận “SAP không có CDC” từ một lần quan sát |
| R02 xuất hiện hai giá trị | Đích hiểu ảnh update thế nào? | Payload, record mode và khóa hiện trạng | Không sửa bằng DISTINCT trên toàn bộ dữ liệu |
| R04 còn ở đích | Ca delete có thuộc khả năng đã chứng minh không? | Sự kiện nguồn, đường chuyển và thao tác đích | Không tự xóa tay R04 trong bảng đang công bố |
| Tổng đúng nhưng thiếu R07/R08 | Đã so tập khóa chưa? | Count và hiệu tập khóa | Không giảm chuẩn nghiệm thu xuống so total |
| Chỉ lần chạy lại mới sai | Replay đang lặp phần nào? | Batch, checkpoint, khóa và phạm vi commit | Không xóa subscription sản xuất để thử lại mò |
| Đích chậm hơn nguồn | Mốc nguồn và mốc công bố có cùng trạng thái chưa? | Watermark/cutoff có nghĩa rõ ràng, log bắt kịp | Không dùng giờ mở story thay mốc dữ liệu |

## 7. Bộ ca nghiệm thu có số kỳ vọng

Các ca độc lập bắt đầu lại từ trạng thái đã nêu. Không cộng delta của các dòng trong bảng để tạo “tổng lỗi chung”. Các mã T không phải lỗi chuẩn SAP.

| Ca | Điều kiện và thao tác | Kết quả bắt buộc hoặc quyết định |
| --- | --- | --- |
| T01 | Nhánh A, chưa có bằng chứng phát hành nguồn cụ thể | Chưa chứng minh cổng P; không ký chỉ từ hướng dẫn tuyến chung |
| T02 | Connector của nhánh C đọc được trang preview | Không dùng preview để phê duyệt giao diện; đánh giá tuyến hợp lệ |
| T03 | Tải đầu bộ S0 đúng phạm vi | 6 dòng/6 khóa, 180 EUR; nhóm 140/40 |
| T04 | Chỉ E1 trên S0 | R02=45; vẫn 6 khóa; 165 EUR |
| T05 | Chỉ E2 và E3 trên S0 | 8 khóa; 180 EUR; R07/R08 đều tồn tại |
| T06 | Chỉ E4 trên S0 và tuyến thực sự hỗ trợ ca xóa | 5 khóa; 140 EUR; không còn R04 |
| T07 | Đủ E1–E4, đã bắt kịp S1 | 7 khóa; 125 EUR; dương 220, âm -95 |
| T08 | S1 nhưng thiếu đồng thời R07/R08 | Total vẫn 125 nhưng chỉ 5 khóa; FAIL đầy đủ |
| T09 | Append ảnh 45/50/-50 vào S0, bỏ delete | 225 EUR; chỉ ra lỗi diễn giải, không bù tay -100 |
| T10 | S1 còn R04 do bỏ qua delete | 8 khóa, 165 EUR; không được ký S1 |
| T11 | Retry đúng quy trình, đích là hiện trạng S1 | 7 khóa, 125 EUR, mỗi khóa một dòng; không tự nhận exactly-once chỉ từ tổng |
| T12 | Append nguyên S1 lần thứ hai vào bảng hiện trạng | 14 dòng, 7 khóa phân biệt, 250 EUR; FAIL |
| T13 | S1 với tài khoản chỉ công ty 1000 | 5 khóa, 125 EUR; không có R05/R06 |
| T14 | Khóa chỉ Document/Item tại S0 | Phát hiện R01/R04 xung đột; từ chối khóa thiếu |
| T15 | Client ODP OData chỉ nhận trang đầu rồi dừng | Không chứng nhận full; phải xác minh đủ mọi trang và trạng thái tiếp tục |
| T16 | Đổi tuyến sang SQL service hoặc đổi source edition | Lập lại phiếu tương thích và kiểm thử; không sao chép nhãn PASS ODP cũ |

Để ký một ca runtime, bảng kết quả cần có kết quả kỳ vọng, quan sát thực tế, tham chiếu bằng chứng, thời gian, danh tính được dùng và người kết luận. Nếu chỉ tính trên fixture của bài, ghi rõ “PASS tính toán fixture”; không viết “đã chạy SAP Datasphere thành công”.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc nguyên nhân | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Xét một chữ ODP thay cho tổ hợp đầy đủ | Bỏ sót khác biệt edition, giao diện và đích | Điền phiếu nguồn–context–interface–consumer–mode trước khi thiết kế |
| Coi mọi connector CDC đều được dùng ODP-RFC | Nhầm khả năng đọc với phạm vi hỗ trợ | Dùng tài liệu SAP áp dụng; tách nhánh không phù hợp và đánh giá tuyến hợp lệ |
| Gán mọi mode của Datasphere cho mọi nguồn | Bỏ qua giao của khả năng nguồn và đích | Kiểm tra ma trận mode và đối tượng thực tế |
| Lấy Initial Only làm bằng chứng delta | Chưa kiểm tra thay đổi nào sau baseline | Chạy ca update, insert, âm và delete trong phạm vi nguồn hỗ trợ |
| Cộng mọi ảnh delta vào tổng | R02 thành tiền phát sinh thêm thay vì giá trị thay thế | Xác minh record mode và mapping sang hiện trạng; kiểm amount từng khóa |
| Đồng nhất số âm với xóa | Mất dòng hủy/điều chỉnh còn phải truy vết | Giữ R08 như dòng âm; chỉ xử lý delete khi có nghĩa xóa đã xác nhận |
| So total mà bỏ qua khóa | Cặp R07/R08 mất nhưng 125 vẫn khớp | So count, key set, dương/âm và số tiền theo khóa |
| Dùng khóa thiếu công ty | R01/R04 bị đè dù đều hợp lệ | Khóa đủ cấp hạt; thử uniqueness và non-null trước deploy |
| Dùng nhãn job xanh để công bố ngay | Có thể chạy xong nhưng thiếu trang, dữ liệu hoặc sai ảnh | Gắn cổng chất lượng với bảng hiện trạng/báo cáo |
| Retry bằng cách xóa trạng thái tùy tiện | Có thể tạo khoảng mất hoặc lặp dữ liệu | Dùng quy trình phục hồi được hỗ trợ và đối chiếu snapshot sau phục hồi |
| Đổi sang OData rồi giữ nguyên giả định RFC | Bỏ qua paging, trạng thái và ngữ nghĩa consumer mới | Đánh giá lại client và bộ thử của tuyến OData |
| Ký bằng tài khoản toàn quyền, chạy bằng tài khoản hẹp | Scope thực không giống phạm vi đã nghiệm thu | Thử lại đúng danh tính, giữ tổng và khóa kỳ vọng theo quyền |

## Bài thực hành

### Bài 1 — Chọn câu kết luận có trách nhiệm

Một nhóm dùng S/4HANA on-premise 2023, một SAPI DataSource chưa có hồ sơ phát hành và công cụ ETL bên thứ ba gọi trực tiếp ODP-RFC. Preview trả 100 dòng. Người quản lý đề nghị ghi “nguồn hỗ trợ full và delta; chỉ cần lên lịch”.

1. Nêu ít nhất bốn điều chưa được chứng minh.
2. Viết lại kết luận trong ba câu, phân biệt cổng hỗ trợ với thử nghiệm.
3. Đề xuất hai nhánh có thể đánh giá tiếp mà không nêu cách vượt kiểm soát giao diện.

### Bài 2 — Tính initial và ba biến thể

Dùng S0/S1 của mục 5. Các biến thể độc lập:

- A: chỉ thay R02 từ 60 xuống 45.
- B: đủ E1–E4 nhưng mất R07/R08.
- C: đủ E1–E4 nhưng R04 vẫn còn.

Tính total, số khóa và một dấu hiệu phát hiện sai cho mỗi biến thể. Vì sao B không thể PASS chỉ từ total?

### Bài 3 — Phân biệt đảo và xóa

Một lập trình viên đề nghị đổi mọi amount âm thành thao tác DELETE theo khóa Document. Giải thích đề nghị đó ảnh hưởng R03, R06, R08 như thế nào. Viết quy tắc an toàn hơn ở mức hợp đồng dữ liệu, không bịa mã record mode chuẩn.

### Bài 4 — Phục hồi và chống nhận định sai

Đích hiện có S1. Một lần phục hồi append lại nguyên tập S1. Hãy tính count vật lý, count khóa phân biệt, total và chỉ ra vì sao “job chạy hai lần” chưa phải lời giải thích đủ để sửa. Viết Given–When–Then cho trạng thái đúng sau retry của bảng hiện trạng này.

### Bài 5 — Cùng tổng, khác quyền

Tại S1, U12 có quyền công ty 1000/2000, U1 chỉ có 1000. Cả hai báo cáo cùng 125 EUR.

1. Mỗi người phải có bao nhiêu khóa và những khóa nào?
2. Một export của U1 có R05/R06 nhưng tổng vẫn 125 có đạt không?
3. Cần bổ sung bằng chứng nào trước khi kết luận quyền không ảnh hưởng kết quả?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** Chưa chứng minh phạm vi hỗ trợ giao diện/consumer, khả năng của DataSource, kiểu delta, chế độ của đích, quyền runtime và khôi phục. Kết luận mẫu: “Preview chỉ chứng minh đã nhận một tập dữ liệu qua cấu hình đang thử, không chứng minh tuyến được hỗ trợ. Phương án bên thứ ba gọi trực tiếp ODP-RFC chưa qua cổng hỗ trợ; nguồn cụ thể cũng chưa qua cổng provider. Chưa ký full/delta hoặc triển khai lịch sản xuất.” Hai nhánh đánh giá: một tuyến SAP-to-SAP được tài liệu hóa phù hợp nhu cầu, chẳng hạn ODP SAPI tới Datasphere với đầy đủ prerequisites; hoặc một đường xuất được hỗ trợ như ODP OData khi provider, dịch vụ và client đáp ứng. Không cam kết hai nhánh này tương đương ngay hoặc đáp ứng mọi đích.

**Bài 2.** A: 165 EUR, 6 khóa, R02=45. B: 125 EUR, 5 khóa R01/R02/R03/R05/R06; thiếu R07/R08 nên FAIL. C: 165 EUR, 8 khóa vì còn R04; FAIL đối chiếu S1. B có đúng total vì hai dòng bị mất cộng bằng 0; tập chứng từ mới là bằng chứng trực tiếp cho độ đầy đủ.

**Bài 3.** R03/R06 là dòng âm còn tồn tại; xóa chúng làm thay đổi tập hợp nghiệp vụ và tổng. R08 là chứng từ bù có khóa riêng, không phải lệnh xóa R07. Quy tắc: căn cứ loại ảnh/sự kiện được nguồn và tuyến công bố cùng mapping đã được kiểm chứng; dấu của amount là thuộc tính measure, không dùng một mình làm loại thao tác. Nếu thiếu thông tin delta, chặn kết luận và làm rõ, không tự đặt quy ước.

**Bài 4.** 14 dòng vật lý, 7 khóa phân biệt, 250 EUR; chênh +125. Cần xác định replay ở lớp nào, đối tượng đích là log hay hiện trạng, cơ chế tiếp tục/commit và mapping nào đã append sai. GWT: Given S0 và E1–E4 được theo dõi đúng phạm vi, When phục hồi theo thủ tục hỗ trợ rồi bắt kịp S1, Then hiện trạng có 7 khóa duy nhất, 125 EUR, R02=45, R04 vắng mặt và R07/R08 đều tồn tại. Không xóa mù dữ liệu để ép count.

**Bài 5.** U12: 7 khóa R01/R02/R03/R05/R06/R07/R08. U1: 5 khóa R01/R02/R03/R07/R08. Export U1 có R05/R06 không đạt dù tổng không đổi; đó là dữ liệu ngoài scope đã chốt. Cần bằng chứng danh tính và quyền hiệu lực, bộ lọc/phạm vi nguồn, tập khóa ở đích và export, snapshot và measure giống nhau. Không được kết luận quyền không ảnh hưởng chỉ từ total.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên context và tên công cụ đích chưa đủ để ký một tuyến ODP?
2. Nêu hai điều một lần full thành công không chứng minh được.
3. Khi nào chuyển sang OData buộc phải kiểm thử lại thay vì chỉ đổi giao thức?
4. Vì sao số bản tin nhận được không bắt buộc bằng số dòng hiện trạng?
5. Dữ liệu công ty 2000 ở S1 khác “không có dữ liệu” ở điểm nào?
6. Nếu delta không chuyển được delete cần thiết, có thể vẫn ghi “hỗ trợ đủ thay đổi” rồi refresh full tùy lúc không?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Còn thiếu source edition/release, đối tượng cụ thể, interface/connection, mode, quyền và bằng chứng runtime. Khả năng là thuộc cả tổ hợp.
2. Không chứng minh delta update/delete, và không chứng minh phục hồi không mất/lặp dữ liệu. Cũng không tự chứng minh phạm vi hỗ trợ giao diện.
3. Luôn phải đánh giá lại các giả định của tuyến mới; đặc biệt đủ trang, delta link/trạng thái, danh tính, ảnh delta và mapping. Không phải mọi API OData đều là ODP OData.
4. Một update có thể có nhiều ảnh kỹ thuật; log nhận và bảng hiện trạng có hạt khác nhau. Cần mapping được xác nhận.
5. 2000 có hai khóa R05/R06 với +25/-25; tổng 0 nhưng có chứng từ phải truy vết. Không dữ liệu có tập khóa rỗng.
6. Không. Phải ghi giới hạn, xét lại yêu cầu hoặc một thiết kế tải đầy đủ được phê duyệt với cổng công bố/khôi phục riêng; không duy trì nhãn năng lực sai.

</details>

## Checklist nghiệm thu hồ sơ ODP

- [ ] Ghi đủ sản phẩm, edition, release/stack và client nguồn.
- [ ] Context và định danh đối tượng nguồn không bị lẫn với tên báo cáo.
- [ ] Giao diện, connection/adapter và consumer được xét như một tổ hợp.
- [ ] Có tài liệu SAP áp dụng và giới hạn, không chỉ bằng chứng connector đọc được.
- [ ] Tải đầu và từng loại thay đổi cần thiết đã có ca kỳ vọng.
- [ ] Khóa đủ cấp hạt, không null/trùng và không đè chéo công ty/hệ nguồn.
- [ ] Record mode/ảnh dữ liệu được ánh xạ đúng trước khi tính hiện trạng.
- [ ] Dòng âm không bị hiểu thành xóa chỉ vì dấu số tiền.
- [ ] Cùng mốc dữ liệu, phạm vi quyền, measure và đơn vị khi đối chiếu.
- [ ] Có count, distinct key, tập khóa và amount theo khóa bên cạnh total.
- [ ] Có ca mất cặp triệt tiêu và ca retry/phát lại.
- [ ] Gián đoạn và giới hạn phục hồi được ghi theo cấu hình thực tế.
- [ ] Chưa đủ dữ liệu hoặc bằng chứng thì chặn công bố/ký nghiệm thu phù hợp.
- [ ] Phân biệt PASS fixture, PASS runtime, chưa thử và không phù hợp hỗ trợ.
- [ ] Đổi tuyến, edition, scope hoặc schema có điều kiện kiểm chứng lại.

## Tài liệu tham khảo

Tài liệu dùng để xác minh phạm vi sản phẩm; fixture, mã logic và ma trận nghiệm thu do bài thiết kế. Chọn đúng phiên bản tài liệu của hệ thống triển khai; những SAP Note yêu cầu đăng nhập cần người có thẩm quyền kiểm tra nội dung đầy đủ, không suy điều kiện từ tiêu đề.

1. [SAP — Operational Data Provisioning FAQs, ODP-RFC Update tháng 11/2026 và Technical FAQ tháng 4/2026](https://d.dam.sap.com/x/mtLbmjf/SAP_Operational_Data_Provisioning__ODP_.pdf): phân biệt ODP-RFC, bên gọi và các nhánh tích hợp hợp lệ.
2. [SAP Help — ODP Source System Connection](https://help.sap.com/docs/SUPPORT_CONTENT/bwdabc/3519028830.html?locale=en-US): provider, context, subscriber và ODQ.
3. [SAP Help — Replication Flow for ODP SAPI Datasources from On-Premise to SAP Datasphere](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518621673.html): một tuyến SAP-to-SAP cụ thể và điều kiện/troubleshooting liên quan.
4. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): khả năng mode phải xét ở cả nguồn lẫn đích.
5. [SAP Help — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html): prerequisites và các điều kiện nguồn/khóa.
6. [SAP Help — Creating a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/25e2bd7a70d44ac5b05e844f9e913471.html): phạm vi đối tượng và giới hạn input parameters.
7. [SAP Help — ODP-based Data Extraction via OData, BW/4HANA 2023](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/584ff8f21d7e40b1be35b5294cfff194.html): tuyến OData và điều kiện provider hỗ trợ delta.
8. [SAP Help — Using the OData Service for Extracting ODP Data](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/50f4ee6253134d3cafa25b9444f0c5a9.html?locale=en-us): paging, delta và trạng thái dịch vụ/client.
9. [SAP Help — Monitoring Delta Queues, NetWeaver 7.31](https://help.sap.com/docs/SAP_NETWEAVER_731_BW_ABAP/6522d0462aeb4909a79c3462b090ec51/7b5bce89037f4897a69b02ecda028517.html?locale=en-US&version=7.31.30): mô hình queue/subscription/request; đối chiếu UI phiên bản thực.
10. [SAP Help — Creating a Replication Flow for SQL Service Exposure](https://help.sap.com/docs/abap-cloud/abap-integration-connectivity/creating-replication-flow-for-sql-service-exposure): tuyến SQL service riêng, không đồng nhất với ODP-RFC.
