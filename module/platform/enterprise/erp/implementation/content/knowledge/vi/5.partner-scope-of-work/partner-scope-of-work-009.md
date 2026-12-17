# Quản lý các giả định hoặc loại trừ có thể gây tranh chấp phạm vi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giả định (assumption)**, **loại trừ (exclusion)**, **phụ thuộc/đầu vào cần cung cấp (dependency)**, **điều kiện nghiệm thu (acceptance criteria)** và **yêu cầu thay đổi (change request)** trong phạm vi công việc của đối tác ERP.
2. Viết giả định và loại trừ bằng ngôn ngữ cụ thể, đo được, chỉ rõ chủ sở hữu, mốc xác nhận và hậu quả khi không thỏa mãn.
3. Nhận diện các vùng dễ tranh chấp trong khảo sát fit-gap, tích hợp, phân quyền, di chuyển dữ liệu, SIT/UAT, cutover và hỗ trợ sau go-live.
4. Quản lý danh mục giả định, bằng chứng xác nhận và quyết định thay đổi có truy vết mà không làm mất kiểm soát phạm vi, tiến độ, chi phí và trách nhiệm chất lượng.
5. Phân tích tình huống tranh chấp giữa doanh nghiệp và đối tác rồi đề xuất cách xử lý dựa trên hợp đồng, tài liệu phạm vi và bằng chứng thực hiện.

Trong **ERP_IMPLEMENTATION**, đối tác hỗ trợ doanh nghiệp lập kế hoạch, lựa chọn giải pháp, khảo sát chênh lệch (fit-gap), cấu hình, tích hợp, phân quyền, chuyển đổi và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ vận hành. Cùng một câu như “đối tác phụ trách migration” có thể được hiểu khác nhau: đối tác viết công cụ nạp, doanh nghiệp làm sạch dữ liệu, hay đối tác phải chịu trách nhiệm cả việc sửa dữ liệu nguồn? Nếu không quy định ranh giới, dự án dễ tranh cãi khi phát sinh công việc, ngay lúc tiến độ chịu nhiều áp lực.

**Trọng tâm bài học:** Biến mọi giả định và loại trừ quan trọng thành một điều kiện **rõ việc, rõ người, rõ thời điểm, rõ cách xác nhận, rõ ảnh hưởng và rõ quy trình ra quyết định**. Mẫu câu trong bài chỉ để học phương pháp; điều khoản sử dụng thực tế phải được điều chỉnh theo hợp đồng, quy chế phê duyệt và pháp luật áp dụng.

## 1. Bối cảnh: phạm vi đối tác được xác định bởi những tài liệu nào?

**Statement of Work (SOW)** hoặc phụ lục phạm vi công việc mô tả đối tác phải giao những gì, đến mức độ nào, trong điều kiện và lịch nào. Tài liệu thường gắn với hợp đồng chính, danh sách deliverable, mốc nghiệm thu, ma trận trách nhiệm và quy trình quản lý thay đổi.

Một bộ hồ sơ triển khai ERP có thể gồm:

| Tài liệu | Câu hỏi cần trả lời | Liên hệ với tranh chấp |
|---|---|---|
| Hợp đồng, SOW và phụ lục đã ký | Đối tác cam kết đầu ra, phạm vi, đơn giá, trách nhiệm, thời hạn và cách nghiệm thu nào? | Là cơ sở chính để phân định công việc, nghĩa vụ và thay đổi, theo thứ tự ưu tiên tài liệu nếu hợp đồng có quy định. |
| Danh mục chức năng/phân hệ, giao diện, dữ liệu | Chính xác bao nhiêu đơn vị, phân hệ, luồng tích hợp, báo cáo, bộ dữ liệu? | Tránh từ “toàn bộ”, “đầy đủ”, “các tích hợp cần thiết” không có danh sách chốt. |
| Biên bản fit-gap và quyết định thiết kế | Khoảng cách nào chấp nhận quy trình chuẩn, khoảng cách nào phải cấu hình/phát triển? | Phát hiện gap không đồng nghĩa gap đã được duyệt để phát triển miễn phí. |
| Kế hoạch, RACI và danh sách nghĩa vụ khách hàng | Ai phải cấp quyền, cung cấp dữ liệu, xác nhận thiết kế, tham gia kiểm thử? | Cho thấy công việc phụ thuộc ai, khi nào và hậu quả khi chậm. |
| Kế hoạch kiểm thử và tiêu chí nghiệm thu | Test case nào, số liệu nào, lỗi mức độ nào được phép tồn tại, ai ký? | Ngăn việc “đã làm xong” bị đánh đồng với “đã được chấp nhận”. |
| Nhật ký quyết định, rủi ro, issue và CR | Điều kiện ban đầu có thay đổi không, ai phê duyệt, chi phí/lịch đổi thế nào? | Tạo đường truy vết giữa phát sinh và phạm vi được điều chỉnh. |

**Điều cần phân biệt:** tài liệu họp, email hay ticket là bằng chứng về trao đổi và tình trạng. Chúng **không tự động thay đổi nghĩa vụ hợp đồng** nếu cơ chế phê duyệt thay đổi yêu cầu một cấp duyệt hoặc hình thức nhất định. Nhóm dự án cần biết tài liệu nào được quyền sửa baseline và cách xử lý nếu các phụ lục mâu thuẫn.

## 2. Năm khái niệm thường bị dùng lẫn nhau

### 2.1. Giả định (assumption)

Giả định là **điều kiện được tạm coi là đúng để lập giá, kế hoạch hoặc giải pháp**, nhưng chưa được xác minh đầy đủ. Ví dụ: “Doanh nghiệp cung cấp dữ liệu khách hàng theo mẫu đã chốt, có mã định danh duy nhất trước đợt migration thử thứ nhất”.

Giả định cần có:

- **Nội dung có thể kiểm tra:** chính xác bộ dữ liệu, chất lượng, định dạng, môi trường hay năng lực nào được giả định?
- **Người xác nhận/đầu mối cung cấp:** data owner, IT, bên thứ ba, đối tác hay người ra quyết định?
- **Hạn và cách kiểm chứng:** kiểm bằng báo cáo profiling, biên bản, mẫu dữ liệu, quyền truy cập hay kết quả thử kết nối?
- **Hậu quả nếu sai:** ai phân tích tác động, phạm vi/công sức nào có thể tăng, có phải trình CR hay không?

Giả định **không phải** một điều kiện mặc định cho phép đối tác thoát mọi trách nhiệm. Việc một giả định sai có dẫn đến thay đổi giá, lịch hoặc phạm vi hay không phải xem đúng cam kết hợp đồng, phân chia trách nhiệm và cơ chế thay đổi đã thống nhất.

### 2.2. Loại trừ (exclusion)

Loại trừ là hạng mục **được nêu rõ là nằm ngoài phạm vi** thực hiện, giá hoặc trách nhiệm của đối tác trong SOW. Ví dụ: “Không bao gồm phát triển hệ thống bán hàng cũ; chỉ bao gồm xây một giao diện nhận đơn hàng vào ERP theo đặc tả trong phụ lục INT-01”.

Loại trừ tốt không được viết mơ hồ kiểu “mọi công việc không đề cập đều ngoài phạm vi” rồi để trống phần chức năng thiết yếu. Cần nêu rõ **ranh giới giao nhận**, bên sẽ thực hiện phần bị loại trừ, điểm cần phối hợp và phương án nếu phần đó không hoàn thành.

### 2.3. Phụ thuộc hoặc nghĩa vụ cung cấp (dependency/customer obligation)

Đây là **đầu vào hoặc hoạt động một bên cần hoàn thành để bên kia làm việc**: doanh nghiệp cung cấp key user 50% thời lượng, IT mở firewall, nhà cung cấp hóa đơn điện tử cấp sandbox; đối tác cung cấp thông số kết nối và lịch hỗ trợ. Phụ thuộc có thể đi cùng giả định nhưng khác về bản chất: giả định là tiền đề lập kế hoạch, phụ thuộc là **việc cụ thể phải được giao và theo dõi hoàn thành**.

### 2.4. Tiêu chí nghiệm thu (acceptance criteria)

Tiêu chí nghiệm thu định nghĩa **khi nào đầu ra được coi là đạt**: giao diện nhận đơn có đối soát số bản ghi và cơ chế xử lý lỗi; dữ liệu công nợ khớp số dư theo mốc chốt; vai trò người dùng không vi phạm quy tắc tách nhiệm vụ đã duyệt; UAT end-to-end có bằng chứng pass. Loại trừ giải thích việc không làm; tiêu chí nghiệm thu giải thích **thế nào là hoàn tất việc có làm**.

### 2.5. Rủi ro, vấn đề và yêu cầu thay đổi

- **Risk:** khả năng một giả định sai hoặc một phụ thuộc không được thực hiện trong tương lai.
- **Issue:** điều kiện đã sai, một đầu vào đã trễ hoặc tranh chấp đã xảy ra.
- **Change request (CR):** đề nghị điều chỉnh phạm vi, thiết kế, chi phí, lịch, nguồn lực hoặc tiêu chí chấp nhận theo cơ chế phê duyệt.

Không phải mọi issue đều là CR có phí. Ví dụ, lỗi do đối tác không đạt đặc tả đã duyệt phải được phân loại theo trách nhiệm hiện có trước khi xem xét một khoản phát sinh.

## 3. Những vùng tranh chấp phổ biến khi triển khai ERP

| Hạng mục | Cách mô tả dễ gây tranh chấp | Câu hỏi phải chốt trước |
|---|---|---|
| **Khảo sát và fit-gap** | “Đối tác đáp ứng yêu cầu nghiệp vụ” | Bao nhiêu quy trình/phân hệ, số vòng workshop và phương pháp xử lý gap? Gap nào đã duyệt để cấu hình hoặc phát triển? |
| **Cấu hình và tùy biến** | “Hỗ trợ tùy chỉnh khi cần” | Danh sách tùy biến được tính giá; tiêu chuẩn chấp nhận, giới hạn sửa đổi, trách nhiệm bảo trì khi nâng cấp? |
| **Báo cáo** | “Bao gồm các báo cáo quản trị” | Mã báo cáo, trường, công thức, bộ lọc, nguồn dữ liệu, định dạng, số lần chỉnh sửa được tính? |
| **Tích hợp** | “Tích hợp ERP với hệ thống hiện hữu” | Tên từng hệ thống, chiều dữ liệu, tần suất, API, cơ chế lỗi, môi trường thử, bên chịu trách nhiệm tại từng đầu kết nối? |
| **Di chuyển dữ liệu** | “Migration dữ liệu thành công” | Miền dữ liệu, lịch sử cần chuyển, số vòng nạp thử, ai làm sạch, mapping, ngưỡng đối soát, ai ký? |
| **Phân quyền** | “Cấu hình role theo yêu cầu” | Danh mục vai trò, ai duyệt quyền, ai kiểm tra segregation of duties (SoD), quyền nhạy cảm và ngoại lệ? |
| **Kiểm thử SIT/UAT** | “Đối tác hỗ trợ kiểm thử đầy đủ” | Ai viết/chạy/duyệt test case, số vòng, loại lỗi, SLA sửa lỗi, điều kiện retest và regression test? |
| **Đào tạo** | “Đào tạo người sử dụng” | Đào tạo key user hay toàn bộ người dùng, số lớp, địa điểm, ngôn ngữ, tài liệu, mức hỗ trợ trực tiếp? |
| **Cutover và go-live** | “Đối tác đảm bảo vận hành ổn định” | Ai chuẩn bị bản sao lưu, chạy job, quyết định go/no-go, xử lý lỗi ngoài giờ, rollback, kiểm tra sau chuyển đổi? |
| **Hypercare và bàn giao** | “Hỗ trợ sau triển khai” | Bao nhiêu tuần, giờ phục vụ, kênh tiếp nhận, mức độ ưu tiên, chỉ số phản hồi/khắc phục, tiêu chí kết thúc? |
| **Bản quyền và bên thứ ba** | “Giải pháp đã bao gồm mọi chi phí” | License, hạ tầng, phí API, thiết bị, chứng thư số, dịch vụ ngoài và ai chịu tiền/gia hạn? |

Đây là các **điểm cần đưa vào phạm vi và hồ sơ xác nhận**, không phải danh sách mặc định đối tác nào cũng phải làm. Trong một dự án hợp đồng trọn gói, nội dung loại trừ và giá khác với hợp đồng tính công; cơ chế xác định phát sinh phải nhất quán với loại hợp đồng.

## 4. Cách viết giả định và loại trừ để có thể thực thi

### 4.1. Sáu thành phần của một điều khoản rõ ràng

Mỗi giả định hoặc loại trừ quan trọng nên trả lời:

1. **Đối tượng:** hệ thống, phân hệ, dữ liệu, đơn vị nghiệp vụ, môi trường hay đầu ra nào?
2. **Ranh giới:** bên nào thực hiện phần nào, cụ thể số lượng/khối lượng/cấp độ?
3. **Điều kiện đo:** tiêu chuẩn, định dạng, ngưỡng, sự kiện xác minh nào?
4. **Thời điểm:** hạn cung cấp, mốc kiểm tra, thời hạn phản hồi sau khi nhận?
5. **Chủ sở hữu và bằng chứng:** cá nhân/vai trò nào ký, ticket/biên bản/báo cáo nào được dùng?
6. **Tác động nếu không đạt:** cách thông báo, xử lý lỗi, phân tích tác động, quyền yêu cầu CR và cấp duyệt; không mặc định tự động tăng phí hoặc gia hạn.

Một câu được viết rõ vẫn phải được **các bên có thẩm quyền thống nhất**. Điều khoản không trở thành ràng buộc chỉ vì tư vấn đã ghi vào slide hay danh sách rủi ro nội bộ.

### 4.2. Từ câu mơ hồ đến câu có thể xác minh

**Ví dụ A — Dữ liệu**

> Chưa rõ: “Khách hàng đảm bảo dữ liệu sạch và cung cấp kịp thời; nếu không, mọi phát sinh tính thêm.”

> Minh họa cách viết rõ: “Đến mốc D-10 trước lần chạy migration thử thứ hai, data owner khách hàng cung cấp tập dữ liệu thuộc danh sách DATA-01 theo mẫu mapping v2 đã được duyệt, có mã định danh không trùng, đầy đủ các trường bắt buộc và báo cáo kiểm tra ngoại lệ. Đối tác kiểm tra cấu trúc trong 2 ngày làm việc, ghi nhận ngoại lệ bằng ticket. Nếu thiếu đầu vào làm ảnh hưởng công việc thuộc đường găng, PM hai bên cùng xác nhận tác động và xử lý theo quy trình CR của hợp đồng; không tự động kết luận tăng phí.”

Trong ví dụ này, **D-10**, “2 ngày” và mã tài liệu là **tham số minh họa**, phải được điền/điều chỉnh theo kế hoạch dự án thực tế. “Không trùng” cần được định nghĩa theo khóa nghiệp vụ và xử lý mối quan hệ dữ liệu liên quan.

**Ví dụ B — Tích hợp**

> Chưa rõ: “Đối tác tích hợp với hệ thống WMS; khách hàng chịu mọi vấn đề phía WMS.”

> Minh họa cách viết rõ: “Đối tác chịu trách nhiệm giao diện INT-02 truyền yêu cầu xuất kho từ ERP đến điểm nhận API của WMS theo đặc tả INT-02 v1.3; doanh nghiệp hoặc nhà cung cấp WMS cung cấp endpoint sandbox, tài khoản thử và tài liệu phản hồi lỗi trước mốc T-15. Việc thay đổi mã API phía WMS sau khi đặc tả được duyệt sẽ được phân tích tác động và trình quyết định thay đổi. Kết quả nghiệm thu bao gồm luồng thành công, luồng bị từ chối và đối soát số thông điệp.”

Phải ghi rõ **đầu nào tạo dữ liệu, đầu nào nhận, ai sửa mỗi hệ thống, ai chịu vận hành**, thay vì coi hai ứng dụng như một khối.

**Ví dụ C — Kiểm thử**

> Chưa rõ: “Đối tác hỗ trợ UAT tối đa một vòng; ngoài phạm vi nếu khách hàng yêu cầu chạy lại.”

> Minh họa cách viết rõ: “SOW bao gồm chuẩn bị môi trường và hỗ trợ thực hiện hai chu kỳ UAT theo kế hoạch UAT-01. Key user thực thi và ghi kết quả; process owner phê duyệt tiêu chí chấp nhận. Những ca phải chạy lại vì lỗi của đầu ra không đạt đặc tả đã duyệt được xử lý theo nghĩa vụ sửa lỗi của hợp đồng; yêu cầu bổ sung quy trình chưa phê duyệt sẽ được đánh giá như CR. Nếu vòng UAT kéo dài vì thiếu người tham gia hoặc đầu vào dữ liệu chưa được cung cấp, hai bên lập biên bản phân tích nguyên nhân và ảnh hưởng lịch/chi phí.”

Cần quy định **“vòng UAT” là gì** (phạm vi ca thử, mốc bắt đầu/kết thúc, tiêu chí đóng lỗi) để tránh việc một vòng bị hiểu là một buổi trình diễn.

### 4.3. Không dùng loại trừ để phủ định tiêu chí đã cam kết

Ví dụ SOW yêu cầu đối tác bàn giao giao diện hóa đơn điện tử chạy được, nhưng một phụ lục khác lại loại trừ “mọi công việc liên quan hóa đơn điện tử” thì có **mâu thuẫn cần giải quyết trước ký hoặc trước thực hiện**, không nên chờ đến UAT. Cần rà soát thứ tự ưu tiên tài liệu, xác định đầu ra thực sự phải bàn giao và sửa cách diễn đạt theo phê duyệt hợp lệ.

Tương tự, một điều khoản “không chịu trách nhiệm chất lượng dữ liệu nguồn” có thể hợp lý khi doanh nghiệp làm sạch dữ liệu; nhưng nó không mặc nhiên loại trách nhiệm của đối tác **đối với lỗi do công cụ chuyển đổi làm mất bản ghi hoặc làm sai quy tắc mapping đã phê duyệt**. Hai loại lỗi phải được chứng minh riêng.

## 5. Thiết lập baseline và danh mục theo dõi giả định

### 5.1. Bộ hồ sơ tối thiểu cần quản lý phiên bản

Để kiểm soát phạm vi đối tác, nên liên kết các tài liệu bằng mã:

- **Scope baseline:** phiên bản SOW, danh mục in-scope/out-of-scope, deliverable, mốc và tiêu chí nghiệm thu.
- **Assumption & exclusion register:** danh mục giả định, loại trừ và phụ thuộc quan trọng; trạng thái chưa xác nhận/đã xác nhận/không còn đúng; chủ sở hữu và bằng chứng.
- **Requirement traceability:** yêu cầu → quyết định fit-gap → thiết kế → cấu hình hoặc chức năng → ca SIT/UAT → nghiệm thu.
- **Decision, issue và CR log:** quyết định có thẩm quyền, sự kiện làm thay đổi tiền đề, ước lượng tác động, chấp thuận và phiên bản sau thay đổi.

Không nên dựa vào bộ slide cuối cùng của cuộc họp nếu danh mục được dùng trong hợp đồng đã khác phiên bản. Một thay đổi thực sự được duyệt cần cập nhật **các tài liệu liên quan**, nhất là kế hoạch, dự toán, bộ kiểm thử và điều kiện nghiệm thu.

### 5.2. Mẫu sổ giả định và loại trừ

| ID | Loại | Nội dung có thể xác minh | Chủ sở hữu xác nhận | Hạn/cổng kiểm soát | Bằng chứng và cách xử lý nếu sai |
|---|---|---|---|---|---|
| AS-01 | Giả định dữ liệu | Dữ liệu khách hàng trong DATA-01 có mã định danh theo quy tắc được duyệt | Data owner khách hàng | Trước mock migration 1 | Báo cáo profiling; thiếu/sai → issue, phân loại nguyên nhân, đánh giá CR nếu thực sự ngoài phạm vi |
| EX-02 | Loại trừ tích hợp | Không sửa mã nguồn WMS; phía WMS do đơn vị được chỉ định phụ trách | Chủ hệ thống WMS, IT | Trước chốt thiết kế tích hợp | SOW + đặc tả INT-02; thiếu đội WMS → xử lý phụ thuộc và ảnh hưởng |
| DP-03 | Phụ thuộc môi trường | IT cung cấp sandbox, credential và kết nối mạng đúng đặc tả | IT doanh nghiệp | Trước SIT | Kết quả connectivity test; không đạt → issue, lịch khắc phục, đánh giá mốc SIT |
| AS-04 | Giả định UAT | Bộ phận nghiệp vụ bố trí key user theo kế hoạch phân bổ đã duyệt | Process owner | Trước UAT | Lịch và xác nhận nhân sự; thiếu → huy động thay thế hoặc xem lại lịch |
| EX-05 | Loại trừ lịch sử dữ liệu | SOW chuyển số dư mở và dữ liệu master, không chuyển toàn bộ chứng từ lịch sử đã khóa sổ | Data owner, process owner | Trước duyệt mapping | Danh sách tập dữ liệu; yêu cầu thêm lịch sử → đánh giá phạm vi, khả năng truy xuất hệ thống cũ |
| AS-06 | Giả định bên thứ ba | Nhà cung cấp hóa đơn điện tử có endpoint thử được cấp trước mốc tích hợp | IT/đơn vị quản lý nhà cung cấp | Trước SIT tích hợp | Thư xác nhận và kết quả gọi API; chậm → escalation với bên thứ ba |

Các mã, ngày và nội dung là **ví dụ học tập**, không phản ánh tình trạng dự án cụ thể. Trong thực tế nên bổ sung độ nghiêm trọng, ảnh hưởng chi phí/tiến độ và liên kết ticket/CR.

### 5.3. Các trạng thái hữu ích

Một giả định có thể được quản lý theo luồng: **Chưa xác minh → Đang xác minh → Xác nhận đúng** hoặc **Không đúng → Phân tích tác động → Quyết định/CR → Đóng**. Giả định đã được xác nhận đúng cũng cần mở lại nếu điều kiện thay đổi, ví dụ nhà cung cấp bên thứ ba đổi phiên bản API trước go-live.

Đối với loại trừ, trạng thái chủ yếu là **đã đề xuất → đã phê duyệt vào SOW → còn hiệu lực/được thay thế bởi thay đổi đã duyệt**. Không cho phép một thành viên tự thêm loại trừ vào hợp đồng sau khi phát hiện công việc khó.

## 6. Trách nhiệm khi giả định sai hoặc phát sinh tranh chấp

### 6.1. Phân vai trong doanh nghiệp và đối tác

| Vai trò | Trách nhiệm trọng tâm |
|---|---|
| **Sponsor/ban chỉ đạo** | Quyết định khi thay đổi vượt quyền PM, ảnh hưởng mục tiêu kinh doanh, ngân sách hoặc mốc go-live. |
| **PM doanh nghiệp và PM đối tác** | Lập hồ sơ phạm vi, duy trì register, xác định bên xử lý, phân tích tác động và chuyển cấp theo hợp đồng. |
| **Process owner** | Xác nhận quy tắc nghiệp vụ, quyết định ưu tiên gap, tiêu chí nghiệm thu và đánh giá tác động quy trình. |
| **Key user/UAT lead** | Cung cấp tình huống thực tế, ghi lỗi và bằng chứng, xác nhận việc chạy các ca UAT. |
| **Data owner** | Phê duyệt định nghĩa, mapping, quy tắc làm sạch, ngưỡng đối soát và chất lượng dữ liệu. |
| **IT** | Xác nhận thiết kế tích hợp, môi trường, bảo mật, quyền, log kỹ thuật, khôi phục và đầu mối hệ thống ngoài. |
| **Đối tác ERP** | Nêu rõ tiền đề giải pháp và phạm vi báo giá; thực hiện deliverable, xuất bằng chứng và thông báo sớm khi điều kiện sai. |
| **Procurement/Legal/Finance** | Kiểm tra các cam kết và cơ chế hợp đồng, đơn giá/chi phí phát sinh, hiệu lực văn bản thay đổi và thẩm quyền ký. |

Một bên có thể vừa được tham vấn vừa trực tiếp thực hiện, nhưng **quyền phê duyệt thay đổi** phải được chỉ định cụ thể trong hợp đồng/điều lệ dự án. Không tự coi chữ ký của một key user trên biên bản test là chấp thuận tăng ngân sách.

### 6.2. Quy trình xử lý có bằng chứng

**Bước 1 — Ghi sự kiện.** Người phát hiện lập issue gắn ID giả định/loại trừ và hạng mục SOW, ghi điều kiện dự kiến, sự thật phát hiện, ngày, phiên bản tài liệu và bằng chứng (log, trích xuất, email chấp thuận, biên bản, test case).

**Bước 2 — Tìm nguyên nhân và phạm vi cam kết.** Hai PM cùng các owner đối chiếu baseline, thứ tự ưu tiên tài liệu, đặc tả và kết quả bàn giao. Phân biệt lỗi do đầu ra không đạt thiết kế, nghĩa vụ khách hàng chưa hoàn thành, yêu cầu mới và điều khoản còn mơ hồ.

**Bước 3 — Đo tác động và phương án.** Đánh giá chi phí tăng thêm, ảnh hưởng đến đường găng, nguồn lực, rủi ro chất lượng, phương án dùng chuẩn ERP, làm tạm có kiểm soát, sửa đầu vào, chuyển đợt triển khai hoặc đề nghị thay đổi.

**Bước 4 — Quyết định theo quyền hạn.** Nếu đây là sửa lỗi thuộc phạm vi, giao người sửa và retest. Nếu thực sự cần thay đổi, trình CR và chỉ cập nhật baseline sau khi cấp có thẩm quyền chấp thuận. Nếu đang tranh chấp, duy trì hồ sơ hai quan điểm, escalate theo cơ chế đã ký; không tự kết luận đối tác được tăng giá hay doanh nghiệp phải chấp nhận một đầu ra chưa đạt.

**Bước 5 — Thực hiện và đóng.** Ghi quyết định, người chịu trách nhiệm, hạn xử lý, điều kiện thử lại, nghiệm thu và ảnh hưởng còn lại; cập nhật SOW/phụ lục, register, thiết kế, lịch, ngân sách và kế hoạch kiểm thử nếu thay đổi được duyệt.

**Bước 6 — Học và phòng ngừa lặp lại.** Kiểm tra các giả định có cùng nguyên nhân: nếu dữ liệu khách hàng thiếu khóa, dữ liệu nhà cung cấp có rủi ro tương tự không? Nếu API của một hệ thống phụ thuộc vendor, các API khác đã được xác minh chưa?

### 6.3. Hồ sơ tranh chấp tối thiểu

| Thành phần | Câu hỏi kiểm chứng |
|---|---|
| Điều khoản và phiên bản | SOW/phụ lục cụ thể nào chi phối công việc? Có điều khoản ưu tiên khi mâu thuẫn không? |
| Diễn biến | Giả định nào sai, đã thông báo khi nào và bằng kênh nào? |
| Bằng chứng | Số liệu, log, đầu vào, bản mẫu, biên bản, test result nào chứng minh? |
| Trách nhiệm | Ai có nghĩa vụ cung cấp/kiểm tra/sửa/duyệt; ai có quyền ra quyết định? |
| Tác động | Công sức phát sinh thuần, lịch đường găng, chất lượng và các phụ thuộc tiếp theo? |
| Các phương án | Sửa trong phạm vi, chuyển đợt, điều chỉnh đặc tả, huy động thêm, change request? |
| Phê duyệt và kết quả | Quyết định cuối, phiên bản baseline mới (nếu có), retest, nghiệm thu và issue còn tồn? |

## 7. Tình huống tổng hợp: một dự án, ba tranh chấp

### 7.1. Bối cảnh giả định

Doanh nghiệp phân phối triển khai ERP cho bán hàng, kho và kế toán. SOW đã ký ghi nhận:

- **Hai giao diện**: ERP gửi đơn xuất sang WMS (INT-01) và nhận trạng thái xuất kho từ WMS (INT-02).
- **Dữ liệu chuyển đổi**: danh mục khách hàng, vật tư, nhà cung cấp và số dư mở tại thời điểm cutover; không bao gồm chuyển toàn bộ chứng từ bán hàng nhiều năm đã khóa sổ.
- **Kiểm thử**: đối tác chuẩn bị môi trường và hỗ trợ hai chu kỳ UAT theo kế hoạch đã duyệt; doanh nghiệp cung cấp key user và xác nhận kết quả nghiệp vụ.
- **Phụ thuộc**: IT doanh nghiệp/nhà cung cấp WMS chịu trách nhiệm cung cấp API, sandbox và người hỗ trợ phía WMS trước mốc tích hợp.

Đến giai đoạn thực hiện, xảy ra ba vấn đề:

**Vấn đề A — API WMS chưa sẵn sàng.** Đối tác ERP báo không thể hoàn tất INT-01 do endpoint chưa cấp. IT doanh nghiệp cho rằng đối tác “chịu trách nhiệm tích hợp” nên phải xử lý toàn bộ. Thực tế cần xem đặc tả và trách nhiệm của từng đầu hệ thống, thời điểm thông báo phụ thuộc và bằng chứng kiểm tra kết nối. Đối tác vẫn phải thực hiện phần ERP đã cam kết; doanh nghiệp/đơn vị WMS phải xử lý phần đầu vào đã giao. Trễ tiến độ hoặc chi phí thêm chỉ được kết luận sau khi phân tích thực tế và điều khoản liên quan.

**Vấn đề B — Đòi chuyển lịch sử bán hàng.** Bộ phận bán hàng yêu cầu chuyển thêm toàn bộ chứng từ 36 tháng trước cutover vào ERP mới để tra cứu trực tiếp. Yêu cầu này **khác phạm vi dữ liệu SOW đã chốt**. Process owner phải đánh giá nhu cầu, có thể cân nhắc giữ hệ thống cũ ở chế độ tra cứu hoặc xây kho dữ liệu; data owner xác nhận nguồn và quy tắc; IT/đối tác ước lượng chuyển đổi, hiệu năng và kiểm thử. Nếu thực hiện bổ sung, cần CR được duyệt.

**Vấn đề C — UAT cần chạy lại.** Trong UAT đầu tiên, kiểm thử phát hiện lỗi mapping làm đơn hàng bị gắn sai kho. Đối tác đề nghị tính thêm phí vì “chỉ có hai vòng UAT”. Cần xác định nguyên nhân lỗi: nếu đối tác không thực hiện đúng mapping đã được phê duyệt, sửa lỗi và thử lại phải được xử lý theo nghĩa vụ chất lượng của hợp đồng; không đủ căn cứ kết luận mỗi lần retest là một vòng bổ sung có phí. Nếu data owner thay đổi quy tắc mapping sau khi đã chốt, phải phân tích phần công sức mới theo cơ chế CR.

### 7.2. Ví dụ tính tác động của một CR hợp lệ

Giả sử doanh nghiệp **đã duyệt** đề xuất phát triển thêm chức năng tra cứu lịch sử 36 tháng thuộc Vấn đề B. Đối tác lập ước lượng **giả định**:

| Phần việc mới | Công thức dự toán | Chi phí |
|---|---|---:|
| Phân tích và phát triển chức năng | 3 chuyên gia × 8 ngày × 4 triệu/ngày | 96 triệu đồng |
| Chuẩn bị dữ liệu và kiểm thử bổ sung | 5 ngày công × 2 triệu/ngày | 10 triệu đồng |
| Môi trường và hỗ trợ chạy thử phát sinh | 7 ngày × 1 triệu/ngày | 7 triệu đồng |
| **Tổng tác động ước tính** | 96 + 10 + 7 | **113 triệu đồng** |

Đây là chi phí phát sinh **theo giả định chưa có trong hợp đồng**; trước khi duyệt, phải trừ phần việc trùng, áp đơn giá/hạn mức hợp đồng thực tế, đánh giá chi phí bên thứ ba và ghi rõ đầu ra mới. Nếu lịch làm ba nhóm việc chạy song song, không thể cộng trực tiếp 8 + 5 + 7 ngày thành 20 ngày chậm go-live; cần đánh giá lịch có phụ thuộc và đường găng.

### 7.3. Điểm quyết định đúng

| Vấn đề | Hướng xử lý | Bằng chứng cần thiết |
|---|---|---|
| A. API thiếu | Xử lý phụ thuộc, phân trách nhiệm hai đầu tích hợp, đánh giá ảnh hưởng; không tự động quy lỗi cho một bên. | SOW/INT-01, đặc tả API, xác nhận sandbox, log kết nối, nhật ký thông báo. |
| B. Thêm lịch sử 36 tháng | Phân tích CR với phương án thay thế; duyệt chi phí, lịch, thiết kế và tiêu chí nghiệm thu trước khi triển khai. | Danh mục dữ liệu đã duyệt, đề nghị mới, ước lượng, quyết định CR. |
| C. Test lại lỗi mapping | Truy nguyên thiết kế được duyệt và nguyên nhân sai; phân biệt sửa lỗi thuộc phạm vi với thay đổi quy tắc mới. | Mapping phiên bản đã ký, dữ liệu nguồn/đích, ticket UAT, kết quả retest. |

Điểm mấu chốt là **không giải quyết tranh chấp bằng một khẩu hiệu** (“đối tác làm hết”, “mọi thứ ngoài tài liệu đều tính thêm”). Cần xem ranh giới nghĩa vụ và chứng cứ tương ứng từng vấn đề.

## 8. Quản lý nghiệm thu, cutover và hỗ trợ để tránh tranh chấp muộn

### 8.1. Nghiệm thu deliverable phải cụ thể

Với mỗi hạng mục, mô tả:

- **Tên đầu ra:** cấu hình phân hệ, giao diện, bộ dữ liệu, tài liệu, runbook hoặc kết quả đào tạo.
- **Đầu vào bắt buộc:** thiết kế và bản mapping đã duyệt, dữ liệu kiểm thử, môi trường, quyền truy cập.
- **Cách kiểm chứng:** test case, đối soát số liệu, kiểm tra quyền/SoD, báo cáo lỗi, performance test nếu trong phạm vi.
- **Người thực hiện và người chấp nhận:** đối tác cung cấp bằng chứng; IT xác nhận kỹ thuật; data owner xác nhận dữ liệu; process owner xác nhận quy trình theo phân quyền dự án.
- **Cách xử lý không đạt:** mức độ lỗi, hạn sửa và retest, quy trình chấp nhận ngoại lệ, thời hạn phản hồi được quy định.

Lưu ý: một điều khoản về **nghiệm thu mặc nhiên** hoặc thời hạn im lặng được coi là chấp nhận, nếu có trong hợp đồng, cần được các bên hiểu và quản lý bằng quy trình nhận bàn giao rõ ràng. Không được suy ra rằng hệ thống đã an toàn chỉ vì thời hạn phản hồi đã qua.

### 8.2. Cutover và rollback cần gắn với ranh giới công việc

Các hoạt động cần xác định chủ sở hữu: đóng băng giao dịch, sao lưu, nạp dữ liệu cuối, chuyển luồng tích hợp, cấp quyền sản xuất, đối soát sau chuyển đổi, quyết định go/no-go, kích hoạt và thực hiện rollback. Đối tác có thể chạy các bước kỹ thuật được giao, nhưng quyết định go-live của doanh nghiệp thuộc cấp có thẩm quyền theo điều lệ dự án; không được dùng câu “đối tác chịu go-live” để thay thẩm quyền đó.

Với rollback, cần ghi **điều kiện kích hoạt, khoảng thời gian có thể quay lui, bản sao phục hồi, giao dịch phát sinh sau cutover và người quyết định**. Nếu không, các bên có thể có ý kiến khác nhau khi sự cố sản xuất xuất hiện.

### 8.3. Hypercare và chuyển sang vận hành

Nêu số tuần/ngày hỗ trợ, giờ làm việc, kênh tiếp nhận, địa điểm/remote, số nhân sự, thời gian phản hồi theo mức ưu tiên, phân loại lỗi và yêu cầu mới, đầu mối vận hành sau khi kết thúc hỗ trợ, tài liệu bàn giao và điều kiện đóng hypercare. Cần phân biệt **sửa lỗi triển khai**, **hỗ trợ vận hành**, **bảo trì sản phẩm** và **yêu cầu tính năng mới** theo nghĩa vụ đã ký.

Ví dụ, câu “hypercare 4 tuần” còn thiếu: 4 tuần kể từ thời điểm nào, có hỗ trợ cuối tuần không, có tối đa bao nhiêu ticket, trường hợp lỗi nghiêm trọng chưa xử lý khi hết 4 tuần sẽ theo cơ chế nào? Cần thống nhất trước thay vì đợi đến giai đoạn sản xuất.

## 9. Checklist rà soát trước ký SOW và trong quá trình thực hiện

| Câu hỏi kiểm soát | Dấu hiệu đạt |
|---|---|
| Mỗi phân hệ/quy trình/báo cáo/giao diện có phạm vi cụ thể? | Danh sách có mã, phiên bản và đầu ra đối chiếu. |
| Điều khoản giả định có cách xác minh, người xác nhận và mốc thời gian? | Register có owner, nguồn bằng chứng, hạn và cách xử lý khi sai. |
| Loại trừ có nói rõ bên nào làm phần bị loại? | Ranh giới và nghĩa vụ bàn giao giữa các bên được xác định. |
| Dữ liệu có phạm vi, thời điểm chốt, trách nhiệm làm sạch và đối soát? | Data inventory, mapping, số vòng chạy thử, tiêu chí và người ký rõ ràng. |
| Tích hợp có quy định mỗi đầu kết nối và bên thứ ba? | Interface inventory, đặc tả API, môi trường, đầu mối, logging và kiểm thử lỗi. |
| Phân quyền có người phê duyệt vai trò và quyền nhạy cảm? | Ma trận vai trò được duyệt, kiểm tra SoD, xử lý ngoại lệ. |
| UAT/SIT và nghiệm thu có tiêu chí, số vòng, cơ chế sửa lỗi? | Test plan, phân cấp lỗi, người xác nhận, cách retest. |
| Chi phí phát sinh và thay đổi lịch có thẩm quyền/đơn giá rõ? | CR process, điều khoản thông báo, tác động và cơ chế phê duyệt. |
| Cutover, rollback, hypercare có ranh giới và chủ sở hữu? | Checklist go/no-go, lịch, runbook, cơ chế chuyển giao và hỗ trợ. |
| Tài liệu mâu thuẫn có được giải quyết? | Điều chỉnh hợp lệ theo thứ tự ưu tiên và quy trình thay đổi. |

Tại các mốc **chốt fit-gap, chốt thiết kế, sẵn sàng dữ liệu, trước SIT/UAT và trước cutover**, PM nên rà lại các giả định chưa được xác minh. Càng đến gần go-live, một giả định sai càng có thể tạo tác động dây chuyền lớn đến lịch, nguồn lực và chất lượng.

## 10. Bài tập tự kiểm tra

### Bài tập 1 — Phân loại

Hãy gắn nhãn **giả định, loại trừ, phụ thuộc, tiêu chí nghiệm thu hoặc CR** cho các phát biểu:

1. “Nhà cung cấp WMS gửi API key sandbox trước mốc INT-TEST.”
2. “Không bao gồm phát triển thêm chức năng ở phần mềm WMS.”
3. “Số lượng chứng từ mở và tổng công nợ sau chuyển đổi khớp số liệu chốt sổ theo tiêu chí đã duyệt.”
4. “Dự kiến bộ dữ liệu khách hàng không có mã định danh trùng theo khóa nghiệp vụ đã định nghĩa.”
5. “Sau khi duyệt thiết kế, phòng bán hàng đề nghị thêm ba cấp chiết khấu không có trong SOW.”

**Tự đối chiếu:** (1) phụ thuộc; (2) loại trừ; (3) tiêu chí nghiệm thu; (4) giả định; (5) đề nghị cần được đánh giá như CR. Một phát biểu thực tế có thể vừa là tiền đề vừa tạo nghĩa vụ; hãy làm rõ trạng thái và người chịu trách nhiệm khi đưa vào hồ sơ dự án.

### Bài tập 2 — Sửa câu mơ hồ

SOW dự thảo viết: “Khách hàng cung cấp dữ liệu sạch; mọi lỗi và chậm trễ liên quan dữ liệu không thuộc trách nhiệm đối tác”. Hãy viết lại thành ít nhất **ba điều khoản kiểm chứng được**, nêu người làm sạch, người xây công cụ chuyển đổi, người ký đối soát, mốc cung cấp và cách xử lý khi sai điều kiện.

**Gợi ý tự đối chiếu:** Có thể tách: (a) data owner chịu trách nhiệm chuẩn hóa dữ liệu nguồn theo danh sách trường và ngưỡng đã duyệt trước mốc xác định; (b) đối tác chịu trách nhiệm mapping/chạy chuyển đổi theo đặc tả đã duyệt và cung cấp log, kiểm soát lỗi; (c) data owner cùng key user đối soát nguồn–đích theo mẫu và ký xác nhận; mọi sai khác được lập issue để phân loại nguyên nhân trước khi đánh giá CR. Không viết một điều khoản miễn trừ tuyệt đối cho lỗi do chính công cụ chuyển đổi gây ra.

### Bài tập 3 — Quyết định về yêu cầu ngoài phạm vi

Sau khi đã nghiệm thu thiết kế, một phòng ban yêu cầu tích hợp thêm hệ thống phân tích dữ liệu mới. Đối tác đề xuất **160 triệu đồng** và **3 tuần**; dự án còn **200 triệu đồng dự phòng ngân sách**, nhưng chỉ còn **1 tuần buffer tiến độ**.

**Câu hỏi:** Có thể chấp nhận triển khai ngay vì còn đủ tiền không? Ai cần tham gia và hồ sơ nào phải cập nhật?

**Tự đối chiếu:** Không đủ cơ sở chấp nhận ngay. Cần xác định đây có thực sự là yêu cầu mới ngoài phạm vi, giá trị ưu tiên so với go-live, tác động đến bảo mật, dữ liệu, tích hợp, SIT/UAT, khả năng làm song song trên đường găng và giải pháp chuyển sang giai đoạn sau. Process owner, IT, data owner, đối tác và PM cùng phân tích; cấp có thẩm quyền phê duyệt thay đổi phạm vi, nguồn tiền và lịch. Nếu được duyệt, cập nhật SOW/phụ lục, kế hoạch, dự toán, thiết kế và test case. Dự phòng tiền còn 200 triệu **không bảo đảm** có thể giữ lịch với chỉ 1 tuần buffer.

## Ghi nhớ

**Giả định** là tiền đề cần xác minh; **loại trừ** là ranh giới công việc được các bên thống nhất; **phụ thuộc** là đầu vào phải có; **tiêu chí nghiệm thu** xác nhận chất lượng đầu ra; **CR** là cơ chế xin quyết định khi cần đổi cam kết. Trong dự án ERP, quản lý tốt các nội dung này đòi hỏi ranh giới cụ thể, mã truy vết, chủ sở hữu, bằng chứng, thời hạn và thẩm quyền phê duyệt. Mục tiêu không phải thắng một cuộc tranh luận về câu chữ, mà là giữ trách nhiệm rõ ràng để tích hợp, dữ liệu, phân quyền, kiểm thử, cutover và hỗ trợ vận hành được bàn giao đúng mục tiêu đã thống nhất.
