# Thực hành bảo vệ một ngoại lệ địa phương bằng bằng chứng thử nghiệm và chi phí duy trì

## 1. Mục tiêu của bài thực hành

Trong chương **Triển khai nhiều đơn vị và bản địa hóa**, một dự án ERP thường phải cân bằng giữa **template toàn cục (global template)** và nhu cầu riêng của từng pháp nhân, quốc gia, chi nhánh hoặc mô hình kinh doanh. Template giúp chuẩn hóa quy trình, dữ liệu, báo cáo, kiểm soát và cách vận hành. Tuy nhiên, có những yêu cầu địa phương thực sự cần thiết do quy định áp dụng, cách thức giao dịch, ngôn ngữ, thuế, chứng từ, ngân hàng hoặc đặc thù vận hành.

Trong dịch vụ **ERP_IMPLEMENTATION**, việc lựa chọn giải pháp, khảo sát fit-gap, thiết kế quy trình, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi và nghiệm thu phải làm rõ ngoại lệ nào được giữ lại, ngoại lệ nào có thể giải quyết bằng cấu hình chuẩn và ngoại lệ nào tạo ra chi phí vận hành lâu dài.

Một ngoại lệ địa phương (*local exception*) không nên được chấp thuận chỉ vì một đơn vị nói rằng “chúng tôi vẫn làm như vậy”. Người đề xuất cần chứng minh:

1. Nhu cầu địa phương là gì, áp dụng cho pháp nhân/quy trình nào và điều gì xảy ra nếu không đáp ứng.
2. Vì sao template chuẩn hoặc cấu hình sẵn có không đáp ứng được.
3. Phương án được đề xuất bảo vệ được nghiệp vụ, dữ liệu, bảo mật, kiểm soát và khả năng tích hợp ra sao.
4. Kịch bản thử nghiệm nào chứng minh phương án hoạt động đúng, kể cả trường hợp lỗi và hồi quy.
5. Tổng chi phí triển khai và duy trì trong nhiều năm là bao nhiêu, ai chịu ngân sách và trách nhiệm vận hành.
6. Ai có quyền phê duyệt, thời hạn xem xét lại và điều kiện để ngoại lệ được thu hẹp hoặc loại bỏ.

**Kết quả cần đạt:** một hồ sơ ngoại lệ địa phương có thể truy vết từ yêu cầu đến bằng chứng thử nghiệm, quyết định kiến trúc, chi phí vòng đời và trách nhiệm sau go-live.

## 2. Template toàn cục và ngoại lệ địa phương

### 2.1. Template toàn cục là gì?

Template toàn cục là tập quy trình, dữ liệu, cấu hình, vai trò, báo cáo và nguyên tắc kiểm soát được tổ chức chọn làm chuẩn dùng chung cho nhiều đơn vị. Nó thường quy định:

- Cấu trúc pháp nhân, đơn vị kinh doanh, tài khoản, trung tâm chi phí và mã dữ liệu dùng chung.
- Quy trình mua hàng, bán hàng, kho, tài chính, phê duyệt và đóng kỳ.
- Nguyên tắc phân quyền, phân tách nhiệm vụ (SoD), nhật ký và kiểm soát nội bộ.
- Cách tích hợp, quy tắc định danh, chuẩn dữ liệu và báo cáo quản trị.
- Cách quản lý phiên bản, thay đổi, kiểm thử, phát hành và hỗ trợ.

Template không có nghĩa mọi đơn vị phải dùng cùng một ngôn ngữ, biểu mẫu, lịch làm việc hoặc cách đáp ứng nghĩa vụ địa phương. Mục tiêu là chuẩn hóa những phần tạo giá trị dùng chung, đồng thời có cơ chế rõ ràng cho khác biệt thực sự cần thiết.

### 2.2. Phân biệt bản địa hóa với ngoại lệ tùy biến

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Bản địa hóa (localization)** | Điều chỉnh để hệ thống sử dụng phù hợp ngôn ngữ, tiền tệ, múi giờ, định dạng ngày/số, lịch, thuế hoặc yêu cầu địa phương. | Hiển thị ngày theo định dạng được đơn vị sử dụng; xử lý tiền tệ và quy tắc làm tròn theo cấu hình đã duyệt. |
| **Cấu hình theo đơn vị** | Dùng khả năng chuẩn của ERP với tham số khác nhau theo pháp nhân/đơn vị. | Mỗi pháp nhân dùng tài khoản ngân hàng, mã thuế, kỳ tài chính hoặc tuyến phê duyệt phù hợp. |
| **Ngoại lệ địa phương** | Một khác biệt so với template toàn cục được chấp thuận vì có căn cứ và phạm vi rõ. | Một pháp nhân cần thêm bước xác minh chứng từ trước khi phát hành theo yêu cầu được xác nhận. |
| **Tùy biến riêng (customization)** | Phát triển hoặc mở rộng ngoài khả năng cấu hình chuẩn để đáp ứng yêu cầu cụ thể. | Thêm quy tắc kiểm tra hoặc giao diện riêng, có mã nguồn và lịch kiểm thử/bảo trì. |

Không phải mọi khác biệt đều cần phát triển phần mềm. Nhiều yêu cầu có thể được giải quyết bằng cấu hình theo pháp nhân, biểu mẫu, workflow chuẩn, tham số hoặc tích hợp với dịch vụ địa phương. Cũng không nên gọi một tùy biến là “bản địa hóa” chỉ để tránh quy trình phê duyệt ngoại lệ.

## 3. Phân loại nhu cầu trước khi đề xuất ngoại lệ

Trước khi đánh giá giải pháp, phân loại yêu cầu theo căn cứ và tác động. Việc phân loại giúp nhóm dự án tránh coi sở thích cá nhân là nghĩa vụ bắt buộc, hoặc ngược lại, bỏ qua yêu cầu pháp lý có ảnh hưởng lớn.

| Nhóm | Dấu hiệu nhận biết | Cách xử lý ban đầu |
|---|---|---|
| **Bắt buộc theo quy định/tuân thủ** | Có văn bản, ý kiến chuyên môn hoặc nghĩa vụ áp dụng cho pháp nhân/hoạt động cụ thể. | Xác minh phạm vi, hiệu lực và cách diễn giải với bộ phận pháp chế/tài chính hoặc chuyên gia có thẩm quyền; ghi nguồn và ngày rà soát. |
| **Bắt buộc do đối tác/thị trường** | Ngân hàng, khách hàng, nhà cung cấp hoặc cổng giao dịch yêu cầu định dạng/kết nối cụ thể. | Lấy đặc tả, hợp đồng hoặc bằng chứng từ bên liên quan; đánh giá phương án chuẩn và tích hợp. |
| **Nhu cầu vận hành địa phương** | Quy trình khác do khối lượng, mô hình kho, ngôn ngữ, lịch hoặc cách tổ chức thực tế. | Đo tác động và so sánh với template; kiểm tra có thể chuẩn hóa mà không làm giảm kiểm soát không. |
| **Ưu tiên hoặc thói quen** | Đơn vị thích biểu mẫu, thao tác hoặc báo cáo cũ nhưng chưa chứng minh lợi ích/điều kiện bắt buộc. | Ưu tiên đào tạo, thay đổi quy trình hoặc cấu hình chuẩn; chưa đủ căn cứ để tạo ngoại lệ. |
| **Hạn chế của giải pháp hiện tại** | Phiên bản, module hoặc tích hợp chưa đáp ứng yêu cầu. | Ghi fit-gap, đánh giá roadmap, cấu hình, mở rộng, tích hợp hoặc giải pháp tạm có kiểm soát. |

Một yêu cầu có thể thuộc nhiều nhóm. Ví dụ, định dạng chứng từ có thể vừa do quy định vừa do cổng của đối tác yêu cầu. Hồ sơ cần nêu rõ **mỗi căn cứ hỗ trợ phần nào của yêu cầu**, tránh dùng một tài liệu chung để biện minh cho toàn bộ tùy biến.

**Quy tắc:** không tự diễn giải quy định pháp luật từ tên trường hoặc ảnh chụp màn hình. Hồ sơ tuân thủ phải có nguồn, phạm vi áp dụng, thời điểm hiệu lực và người chuyên môn xác nhận. Nếu chưa xác minh được, đánh dấu **chờ xác minh**, không gắn nhãn “bắt buộc theo luật”.

## 4. Thứ tự đánh giá phương án

Khi có đề xuất ngoại lệ, nhóm kiến trúc và chủ quy trình nên đánh giá theo thứ tự sau. Thứ tự này giúp hạn chế tùy biến không cần thiết và giữ khả năng nâng cấp.

1. **Dùng quy trình chuẩn:** kiểm tra lại yêu cầu nghiệp vụ; có thể đơn vị đang mô tả cách làm cũ chứ không phải kết quả bắt buộc.
2. **Cấu hình theo pháp nhân/đơn vị:** dùng tham số, trường, workflow, biểu mẫu hoặc quyền chuẩn đã được sản phẩm hỗ trợ.
3. **Tận dụng khả năng bản địa hóa/ứng dụng được hỗ trợ:** đánh giá module hoặc gói localization có nguồn gốc, phiên bản và chính sách cập nhật rõ.
4. **Tích hợp với dịch vụ/hệ thống chuyên biệt:** để ERP giữ dữ liệu và quy trình lõi, hệ thống địa phương xử lý phần chuyên sâu theo hợp đồng giao tiếp.
5. **Tùy biến có giới hạn:** chỉ phát triển khi các phương án trên không đáp ứng yêu cầu đã chứng minh; phải định nghĩa chủ sở hữu mã, kiểm thử, bảo trì và tác động nâng cấp.
6. **Quy trình thủ công có kiểm soát hoặc hoãn:** chỉ dùng khi rủi ro chấp nhận được, có người chịu trách nhiệm, đối soát, thời hạn và kế hoạch kết thúc.
7. **Từ chối yêu cầu:** nếu chỉ là sở thích, không có giá trị tương xứng hoặc làm suy yếu kiểm soát chung.

Không bắt buộc mọi yêu cầu phải đi qua đủ bảy phương án nếu có bằng chứng rõ rằng một lựa chọn không khả thi. Tuy nhiên, quyết định phải giải thích **đã xem xét phương án nào, vì sao loại và tác động còn lại**.

### 4.1. Tiêu chí so sánh

| Tiêu chí | Câu hỏi |
|---|---|
| Phù hợp nghiệp vụ/tuân thủ | Có đáp ứng đúng nhu cầu đã xác minh không? Có tạo thêm rủi ro hoặc vi phạm kiểm soát khác không? |
| Phạm vi ảnh hưởng | Chỉ một pháp nhân, nhiều đơn vị hay toàn bộ template? Có ảnh hưởng báo cáo hợp nhất không? |
| Tính chuẩn và khả năng nâng cấp | Có dùng API/cấu hình được hỗ trợ không? Có sửa trực tiếp lõi sản phẩm hoặc tạo phụ thuộc vào bản vá riêng không? |
| Dữ liệu và tích hợp | Có thay đổi cấu trúc, khóa, định danh, luồng trao đổi hoặc nguồn dữ liệu chuẩn không? |
| Phân quyền và kiểm toán | Có thể truy vết ai tạo/sửa/duyệt? Có phá vỡ SoD hoặc quyền tối thiểu không? |
| Kiểm thử và phát hành | Có thể tái hiện, chạy hồi quy và triển khai an toàn qua các môi trường không? |
| Tổng chi phí vòng đời | Chi phí ban đầu, giấy phép, hỗ trợ, kiểm thử, nâng cấp, đào tạo và vận hành hằng năm là bao nhiêu? |
| Khả năng loại bỏ | Khi không còn cần ngoại lệ, có thể tắt và quay về template bằng cách nào? |

## 5. Tình huống thực hành giả định: ngoại lệ LOCAL-01

**Bối cảnh giả định:** Tập đoàn An Phát triển khai ERP cho ba pháp nhân ở ba thị trường. Template toàn cục đã có quy trình mua hàng, nhận hàng, đối chiếu hóa đơn và ghi nhận công nợ. Pháp nhân **AP-VN** đề xuất ngoại lệ **LOCAL-01**: trước khi ghi nhận một số chứng từ mua hàng thuộc nhóm giao dịch địa phương, hệ thống cần kiểm tra thêm thông tin tham chiếu và lưu bằng chứng xác nhận từ một dịch vụ bên ngoài. Nhóm dự án cần xác minh yêu cầu này có thật sự áp dụng, loại chứng từ nào chịu tác động và có thể xử lý bằng cấu hình/tích hợp chuẩn hay không.

Đây là **tình huống mô phỏng để học cách lập hồ sơ**. Nó không khẳng định một yêu cầu pháp lý cụ thể ở Việt Nam, không mô tả nghĩa vụ thuế hiện hành và không thay thế ý kiến của bộ phận pháp chế hoặc chuyên gia thuế.

### 5.1. Mô tả yêu cầu

| Thuộc tính | Nội dung giả định |
|---|---|
| Mã ngoại lệ | LOCAL-01 |
| Đơn vị | AP-VN, pháp nhân tại Việt Nam |
| Quy trình | Mua hàng → nhận hàng → đối chiếu hóa đơn → ghi nhận công nợ |
| Đề xuất | Bổ sung bước kiểm tra thông tin tham chiếu và lưu kết quả xác minh bên ngoài trước khi ghi nhận nhóm chứng từ được xác định. |
| Phạm vi giao dịch | Chỉ nhóm chứng từ được chủ tài chính/pháp chế xác nhận; không áp dụng mặc định cho mọi hóa đơn mua. |
| Chủ nghiệp vụ | Chủ quy trình mua hàng và kế toán phải trả AP-VN |
| Chủ kỹ thuật | Kiến trúc sư giải pháp/tích hợp ERP và chủ dịch vụ xác minh |
| Rủi ro nếu không xử lý | Có thể ghi nhận chứng từ thiếu căn cứ hoặc không truy xuất được bằng chứng theo yêu cầu đã xác minh. |
| Rủi ro nếu tùy biến sai | Giao dịch bị chặn nhầm, dữ liệu tham chiếu không đồng bộ, khó nâng cấp và phát sinh chi phí bảo trì. |

### 5.2. Các câu hỏi cần làm rõ

1. Yêu cầu tham chiếu áp dụng cho loại chứng từ, nhà cung cấp, thời điểm hoặc pháp nhân nào?
2. Nguồn nào là chuẩn để xác định trạng thái hợp lệ: ERP, dịch vụ ngoài hay tài liệu được chủ nghiệp vụ duyệt?
3. Kiểm tra phải diễn ra khi tạo nháp, gửi duyệt, ghi sổ hay trước thanh toán?
4. Dịch vụ ngoài có API, SLA, mã phản hồi, cơ chế xác thực, giới hạn tần suất và môi trường thử nghiệm không?
5. Khi dịch vụ không khả dụng, giao dịch phải chờ, chuyển kiểm tra thủ công hay có quy trình ngoại lệ? Ai được phép quyết định?
6. Bằng chứng nào cần lưu, trong bao lâu và ai được truy cập?
7. Yêu cầu có thay đổi theo pháp nhân hoặc thời điểm hiệu lực không?

Nếu chưa có câu trả lời, không nên thiết kế một quy tắc chặn chung cho mọi chứng từ. Ghi rõ giả định, người cần xác nhận và hạn quyết định trước khi chốt giải pháp.

## 6. Lập hồ sơ ngoại lệ và ma trận quyết định

### 6.1. Sổ đăng ký ngoại lệ địa phương

Mỗi ngoại lệ nên có một ID ổn định và tối thiểu các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| ID, tên, phiên bản | Định danh duy nhất và lịch sử thay đổi. |
| Pháp nhân/địa điểm/phạm vi | Đơn vị, quốc gia, phân hệ, loại giao dịch, người dùng và thời điểm áp dụng. |
| Nhu cầu và căn cứ | Mô tả kết quả cần đạt, nguồn quy định/hợp đồng/đặc tả hoặc dữ kiện vận hành. |
| Khoảng cách với template | Nêu chức năng chuẩn đã thử/đã xem xét và phần chưa đáp ứng. |
| Phương án thay thế | Cấu hình, localization chuẩn, tích hợp, tùy biến, thủ công hoặc hoãn. |
| Dữ liệu và kiểm soát | Trường dữ liệu, system of record, quyền, SoD, log, lưu giữ và đối soát. |
| Bằng chứng kiểm thử | Phiên bản, môi trường, dữ liệu, test case, kết quả, lỗi và người xác nhận. |
| Chi phí vòng đời | Chi phí ban đầu, chi phí lặp lại, nâng cấp, hỗ trợ, đào tạo và đơn vị chịu ngân sách. |
| Quyết định và owner | Người đề xuất, chủ nghiệp vụ, kiến trúc, tài chính, bảo mật/pháp chế và cấp phê duyệt. |
| Thời hạn và điều kiện rà soát | Ngày hiệu lực, ngày đánh giá lại, trigger hết hiệu lực và kế hoạch loại bỏ. |

### 6.2. Ma trận lựa chọn cho LOCAL-01

| Phương án | Mô tả | Ưu điểm | Rủi ro/chi phí cần kiểm tra |
|---|---|---|---|
| A. Cấu hình chuẩn | Dùng tham số hoặc workflow chuẩn để yêu cầu trường tham chiếu và người duyệt xác nhận. | Ít mã riêng, thường dễ nâng cấp. | Có thể không kiểm tra được trạng thái từ dịch vụ ngoài; phụ thuộc khả năng chuẩn của phiên bản. |
| B. Tích hợp dịch vụ xác minh | ERP gọi API hoặc nhận kết quả từ dịch vụ; lưu mã tham chiếu, trạng thái và dấu vết. | Tách trách nhiệm xác minh, có thể dùng lại cho nhiều đơn vị. | Phụ thuộc dịch vụ, SLA, bảo mật, lỗi mạng, chống gửi lặp và chi phí tích hợp. |
| C. Tùy biến trong ERP | Bổ sung validation/workflow riêng cho AP-VN. | Có thể đáp ứng chính xác điều kiện địa phương. | Chi phí phát triển, kiểm thử hồi quy, phụ thuộc phiên bản và bảo trì. |
| D. Kiểm tra thủ công có kiểm soát | Người được ủy quyền kiểm tra, lưu bằng chứng và nhập trạng thái theo quy trình. | Có thể là giải pháp chuyển tiếp khi tích hợp chưa sẵn sàng. | Tốn nhân lực, dễ sai thao tác, cần SoD, giám sát và thời hạn kết thúc. |

**Không chọn sẵn phương án B hoặc C chỉ vì yêu cầu được gọi là ngoại lệ.** Nhóm kiến trúc phải thử phương án A và xác định giới hạn thực tế. Nếu B đáp ứng đầy đủ và có dịch vụ ổn định, cần so sánh tổng chi phí và rủi ro của B với C. Nếu D được dùng tạm thời, phải có ngày hết hiệu lực và điều kiện chuyển sang phương án đích.

### 6.3. Quyết định có điều kiện

Một quyết định hợp lệ cho LOCAL-01 có thể ghi theo mẫu:

> Chấp thuận có điều kiện cho AP-VN đối với đúng nhóm chứng từ được chủ tài chính/pháp chế xác nhận. Trước khi ghi nhận, hệ thống phải lưu mã tham chiếu, kết quả xác minh, thời điểm, nguồn trả lời và người xử lý. Kiến trúc ưu tiên kiểm tra khả năng cấu hình chuẩn; nếu không đáp ứng, đánh giá tích hợp dịch vụ ngoài. Chỉ phát triển tùy biến sau khi có kết quả fit-gap, test proof, ước tính chi phí duy trì và phê duyệt của hội đồng kiến trúc. Quy trình thủ công chỉ được dùng trong giai đoạn chuyển tiếp có owner, đối soát và ngày kết thúc.

Đây là **mẫu diễn đạt**, không phải phê duyệt thực tế cho bất kỳ pháp nhân nào.

## 7. Gói bằng chứng thử nghiệm để bảo vệ ngoại lệ

Một ngoại lệ chỉ có cơ sở khi bằng chứng trả lời được cả hai câu hỏi: **vì sao template không đủ** và **phương án được đề xuất có an toàn, vận hành được hay không**.

### 7.1. Bằng chứng trước khi quyết định

| Nhóm bằng chứng | Nội dung |
|---|---|
| Căn cứ yêu cầu | Tài liệu/đặc tả, nguồn, phiên bản, ngày hiệu lực, phạm vi pháp nhân và người chuyên môn xác nhận. |
| Mô tả hiện trạng | Quy trình hiện tại, mẫu chứng từ, dữ liệu mẫu đã che thông tin nhạy cảm, khối lượng và lỗi gặp phải. |
| Bằng chứng fit-gap | Phiên bản ERP, cấu hình đã thử, thao tác, kết quả và giới hạn được quan sát. |
| Phân tích phương án | Cấu hình chuẩn, localization, tích hợp, tùy biến và quy trình chuyển tiếp; lý do chọn/loại. |
| Phân tích rủi ro | Dữ liệu sai, chặn nhầm, bỏ qua kiểm soát, quyền truy cập, gián đoạn dịch vụ, nâng cấp và hỗ trợ. |
| Ước tính chi phí | Phát triển, triển khai, tích hợp, kiểm thử, license, vận hành, bảo trì và nâng cấp theo kỳ. |

Nếu chỉ có ảnh chụp yêu cầu của một người dùng mà không có nguồn, phiên bản hoặc xác nhận chủ nghiệp vụ, bằng chứng chưa đủ để khẳng định ngoại lệ là bắt buộc.

### 7.2. Thiết kế test case

| ID | Tình huống thử | Kết quả cần chứng minh |
|---|---|---|
| LOC-01 | Chứng từ thuộc phạm vi ngoại lệ, tham chiếu hợp lệ. | Kết quả xác minh được lưu, giao dịch đi tiếp theo đúng workflow. |
| LOC-02 | Chứng từ thuộc phạm vi nhưng thiếu tham chiếu. | Bị chặn hoặc chuyển trạng thái xử lý đúng quy tắc; có lý do và owner. |
| LOC-03 | Dịch vụ xác minh trả kết quả không hợp lệ. | Không ghi nhận như trường hợp đạt; lưu mã lỗi và dấu vết. |
| LOC-04 | Dịch vụ ngoài timeout/mất kết nối. | Hành vi đúng theo chính sách: chờ, thử lại có kiểm soát hoặc quy trình ngoại lệ được duyệt; không tự mặc định hợp lệ. |
| LOC-05 | Gửi lại cùng yêu cầu xác minh. | Không tạo bản ghi hoặc giao dịch trùng; có khóa định danh và log. |
| LOC-06 | Người dùng không có quyền sửa kết quả xác minh. | Bị từ chối; quyền thay đổi và phê duyệt được tách biệt. |
| LOC-07 | Chứng từ của pháp nhân khác không thuộc ngoại lệ. | Không bị áp dụng nhầm quy tắc AP-VN. |
| LOC-08 | Chuyển ngày hiệu lực hoặc thay đổi phiên bản quy tắc. | Áp dụng đúng chính sách tại thời điểm giao dịch; có lịch sử phiên bản. |
| LOC-09 | Nâng cấp ERP hoặc cập nhật ứng dụng localization. | Kiểm thử hồi quy chứng minh ngoại lệ vẫn đúng hoặc được xử lý theo kế hoạch tương thích. |
| LOC-10 | Báo cáo/đối soát cuối kỳ. | Có thể truy vết chứng từ, trạng thái, nguồn xác minh và các giao dịch bị giữ. |

### 7.3. Kiểm thử nhiều đơn vị và không ảnh hưởng template

Ngoại lệ chỉ dành cho AP-VN phải được kiểm tra trên ít nhất hai nhóm:

- **Đơn vị có ngoại lệ:** giao dịch thuộc đúng phạm vi phải áp dụng kiểm tra địa phương.
- **Đơn vị không có ngoại lệ:** giao dịch tương đương phải tiếp tục chạy theo template toàn cục, không bị thêm bước hoặc bị chặn ngoài ý muốn.

Đây là kiểm tra tránh **lan truyền ngoại lệ (exception leakage)**. Cần thử cả pháp nhân có cấu hình gần giống, người dùng có nhiều vai trò, giao dịch được tạo qua API, và giao dịch chạy theo batch. Một quy tắc được kiểm tra đúng trên màn hình nhưng bị bỏ qua qua giao diện tích hợp vẫn là lỗi thiết kế.

### 7.4. Tiêu chí chấp nhận bằng chứng

- Có ID test, phiên bản ERP/add-on, môi trường, ngày giờ và cấu hình liên quan.
- Có dữ liệu đầu vào, trạng thái trước/sau, kết quả mong đợi và kết quả thực tế.
- Có log hoặc ảnh chứng minh hành vi, không chỉ có trạng thái “hoàn thành”.
- Có người thực hiện, người xem xét và chủ quy trình chấp nhận.
- Lỗi được phân loại nghiêm trọng, có owner, thời hạn, retest và kết quả đóng.
- Có kết quả hồi quy trên các đơn vị không dùng ngoại lệ và các quy trình liên quan.

**Không đánh dấu PASS** nếu chưa chạy trên phiên bản thực tế hoặc chỉ đọc tài liệu. Dùng trạng thái rõ như **PASS, FAIL, BLOCKED, NOT RUN, DOC ONLY** để tránh biến giả định thành bằng chứng.

## 8. Chi phí vòng đời của một ngoại lệ

Chi phí của ngoại lệ không kết thúc khi tính năng được phát triển. Mỗi thay đổi có thể tạo nghĩa vụ kiểm thử, cập nhật, hỗ trợ, giám sát, tài liệu, đào tạo và xử lý lỗi trong suốt thời gian hệ thống hoạt động.

### 8.1. Các cấu phần chi phí

| Cấu phần | Ví dụ |
|---|---|
| Phân tích và thiết kế | Workshop, pháp chế/tài chính xác nhận yêu cầu, fit-gap, kiến trúc và đặc tả. |
| Phát triển/cấu hình | Cấu hình tham số, workflow, module, API, báo cáo hoặc code riêng. |
| Kiểm thử và phát hành | Unit, SIT, UAT, kiểm thử bảo mật, hồi quy, triển khai và rollback. |
| Dịch vụ/giấy phép | Phí API, license module, môi trường, chứng thư hoặc dịch vụ bên ngoài nếu có. |
| Vận hành | Giám sát, đối soát, xử lý lỗi, người hỗ trợ, lưu trữ log và quản trị dữ liệu. |
| Bảo trì và nâng cấp | Tương thích phiên bản, cập nhật localization, sửa lỗi, chạy regression và kiểm tra sau nâng cấp. |
| Đào tạo và tài liệu | Hướng dẫn người dùng, đào tạo người thay thế, cập nhật SOP và tài liệu vận hành. |
| Rủi ro gián đoạn | Chi phí xử lý giao dịch bị giữ, thao tác thủ công, khôi phục hoặc chậm đóng kỳ. |

### 8.2. Công thức TCO

Với khoảng thời gian đánh giá \(N\) năm:

\[
\begin{aligned}
TCO_N ={}& C_{\text{phân tích}} + C_{\text{xây dựng}} + C_{\text{triển khai}}\\
&+ \sum_{t=1}^{N}(C_{\text{license},t}+C_{\text{vận hành},t}
+C_{\text{hỗ trợ},t}+C_{\text{đào tạo},t})\\
&+ \sum_{k=1}^{K}C_{\text{nâng cấp/hồi quy},k}
+ C_{\text{rủi ro dự kiến}}
\end{aligned}
\]

Trong đó:

- Chi phí ban đầu chỉ tính một lần cho phân tích, phát triển và triển khai.
- Chi phí định kỳ gồm license, dịch vụ ngoài, giám sát, nhân lực vận hành và hỗ trợ.
- Chi phí nâng cấp/hồi quy phát sinh theo từng đợt nâng cấp hoặc thay đổi lớn; không nên giả định năm nào cũng bằng nhau.
- Chi phí rủi ro dự kiến phải có căn cứ xác suất/tác động hoặc được trình bày riêng theo kịch bản; không cộng trùng khoản đã nằm trong chi phí hỗ trợ.

Nếu cần so sánh giá trị hiện tại, có thể chiết khấu dòng tiền theo tỷ lệ được bộ phận tài chính phê duyệt. Với quyết định vận hành ngắn hạn, TCO danh nghĩa nhiều năm vẫn hữu ích, nhưng phải ghi rõ giả định lạm phát, tỷ giá, tăng license, số lượng giao dịch và số lần nâng cấp.

### 8.3. Ví dụ so sánh ba phương án trong ba năm

Các con số dưới đây **hoàn toàn giả định**, đơn vị **triệu VND**, không phải báo giá của nhà cung cấp hay ước tính cho doanh nghiệp thật. Giả định quy mô giao dịch và số pháp nhân không đổi trong ba năm.

| Khoản chi | A. Cấu hình chuẩn | B. Tích hợp dịch vụ ngoài | C. Tùy biến riêng |
|---|---:|---:|---:|
| Phân tích/triển khai ban đầu | 80 | 140 | 180 |
| Vận hành/hỗ trợ mỗi năm | 20 | 35 | 35 |
| Phí dịch vụ ngoài mỗi năm | 0 | 30 | 0 |
| Một lần nâng cấp/hồi quy trong 3 năm | 20 | 35 | 60 |
| **TCO 3 năm** | **160** | **370** | **345** |

Tính toán:

\[
\begin{aligned}
TCO_A &= 80 + 3\times20 + 20 = 160\\
TCO_B &= 140 + 3\times(35+30) + 35 = 370\\
TCO_C &= 180 + 3\times35 + 60 = 345
\end{aligned}
\]

Trong ví dụ, A rẻ nhất nhưng chỉ được chọn nếu cấu hình chuẩn **thực sự đáp ứng** yêu cầu đã xác minh. Nếu A không đáp ứng, so sánh B và C: B có chi phí TCO cao hơn C 25 triệu trong giả định này, nhưng có thể giảm phụ thuộc vào code riêng; C có thể chủ động hơn trong một số khía cạnh nhưng tốn hồi quy/nâng cấp hơn. Cần đánh giá cả SLA, rủi ro dịch vụ ngoài, khả năng thay thế nhà cung cấp, năng lực đội vận hành và tính sẵn sàng của kiến trúc.

Không kết luận phương án B hoặc C tốt hơn chỉ từ tổng tiền. Nếu một phương án không đáp ứng yêu cầu bắt buộc hoặc phá vỡ kiểm soát, nó không phải lựa chọn hợp lệ dù chi phí thấp.

### 8.4. Chi phí theo nhiều đơn vị

Một ngoại lệ ban đầu chỉ dùng cho một pháp nhân có thể được yêu cầu mở rộng cho các đơn vị khác. Trước khi nhân rộng, cần xác định:

- Chi phí cố định dùng chung (thiết kế, code, kết nối) và chi phí biên theo pháp nhân (mapping, cấu hình, kiểm thử, đào tạo).
- Đơn vị nào trả license/dịch vụ ngoài và ai chịu phí vận hành chung.
- Có cần thay đổi dữ liệu, ngôn ngữ, tiền tệ, quy tắc địa phương hoặc điều kiện bảo mật theo thị trường không.
- Việc dùng chung ngoại lệ có làm tăng phạm vi ảnh hưởng và số kịch bản regression không.

Không chia đều chi phí cho các pháp nhân nếu cách phân bổ không phản ánh thỏa thuận và mức sử dụng. Tài chính tập đoàn cần phê duyệt nguyên tắc phân bổ, mã chi phí và ngân sách duy trì.

## 9. Quản trị phê duyệt và trách nhiệm

Một ngoại lệ địa phương có thể ảnh hưởng nhiều bộ phận, vì vậy quyết định không nên chỉ thuộc người yêu cầu hoặc đội triển khai.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ nghiệp vụ địa phương | Mô tả nhu cầu, phạm vi giao dịch, tác động nếu không đáp ứng và chấp nhận quy trình tại đơn vị. |
| Tài chính/kế toán địa phương | Xác nhận tác động chứng từ, hạch toán, đối soát, kỳ đóng sổ và chi phí. |
| Pháp chế/tuân thủ/chuyên gia liên quan | Xác nhận căn cứ và phạm vi áp dụng của yêu cầu bắt buộc khi cần. |
| Kiến trúc sư giải pháp/tập đoàn | Đánh giá độ lệch template, ảnh hưởng nhiều đơn vị, khả năng nâng cấp và phương án thay thế. |
| IT/tích hợp/bảo mật | Xác nhận kiến trúc, dữ liệu, quyền, log, vận hành và rủi ro an ninh. |
| Đối tác triển khai | Ước tính, đề xuất giải pháp, cung cấp cấu hình/code, test evidence và tài liệu trong SOW. |
| Tài chính tập đoàn/chủ ngân sách | Chấp thuận TCO, ngân sách và nguyên tắc phân bổ chi phí. |
| Hội đồng kiến trúc/ban chỉ đạo | Phê duyệt ngoại lệ theo mức ảnh hưởng, thời hạn và thẩm quyền đã quy định. |

### 9.1. Cấp phê duyệt gợi ý

- Ngoại lệ chỉ là tham số cấu hình trong phạm vi template, không ảnh hưởng kiểm soát: chủ quy trình và chủ template có thể phê duyệt theo quy chế.
- Ngoại lệ thay đổi workflow, báo cáo hoặc dữ liệu của một pháp nhân: cần chủ nghiệp vụ, IT/kiến trúc, tài chính và các owner liên quan.
- Ngoại lệ thêm code, giao diện mới, ảnh hưởng nhiều đơn vị hoặc tạo chi phí duy trì đáng kể: cần hội đồng kiến trúc và chủ ngân sách phê duyệt.
- Ngoại lệ liên quan yêu cầu tuân thủ, bảo mật, dữ liệu nhạy cảm hoặc hạch toán trọng yếu: phải có xác nhận chuyên môn tương ứng; không được miễn kiểm soát chỉ bằng phê duyệt dự án thông thường.

Quyền thực tế phải theo governance và hợp đồng của doanh nghiệp. Ma trận trên là khuyến nghị tổ chức, không thay thế thẩm quyền pháp lý.

## 10. Quản lý ngoại lệ trong rollout nhiều đơn vị

### 10.1. Tách template core và lớp địa phương

Kiến trúc nhiều đơn vị nên xác định rõ:

1. **Global core:** quy trình, dữ liệu, kiểm soát và báo cáo dùng chung; thay đổi cần đánh giá tác động toàn tổ chức.
2. **Localization package:** cấu hình hoặc thành phần bản địa hóa có phiên bản, nguồn hỗ trợ và lịch cập nhật.
3. **Entity configuration:** tham số riêng theo pháp nhân như tài khoản, kỳ, kho, thuế, tiền tệ hoặc người phê duyệt.
4. **Approved exception:** phần khác biệt có mã, phạm vi, lý do, test suite và chi phí duy trì.
5. **Temporary workaround:** giải pháp tạm có owner, giới hạn, đối soát và ngày hết hiệu lực.

Không nên để ngoại lệ ẩn trong code hoặc cấu hình không có tên. Nếu một tham số địa phương ảnh hưởng dữ liệu hoặc workflow, phải có tài liệu để người vận hành biết nó tồn tại và vì sao.

### 10.2. Thứ tự rollout

Một cách tiếp cận có kiểm soát là:

- **Pilot:** thử template và ngoại lệ ở một pháp nhân đại diện; kiểm tra cả luồng chuẩn lẫn trường hợp địa phương.
- **Wave tiếp theo:** tái sử dụng core, áp dụng localization/config phù hợp; kiểm tra chênh lệch của từng đơn vị trước khi bật.
- **Đơn vị khác biệt cao:** lập fit-gap và hồ sơ riêng; không sao chép ngoại lệ của pilot nếu căn cứ hoặc nghiệp vụ không giống.
- **Sau mỗi wave:** tổng hợp lỗi, chi phí thực tế, thời gian hỗ trợ, ảnh hưởng tới template và cập nhật tài liệu.

### 10.3. Ngăn ngoại lệ lan sang đơn vị không áp dụng

Phải kiểm tra điều kiện chọn pháp nhân/đơn vị ở cả cấu hình, dữ liệu, giao diện và báo cáo. Test case cần chứng minh:

- Giao dịch AP-VN thuộc phạm vi được áp dụng LOCAL-01.
- Giao dịch ở pháp nhân khác không bị thêm bước hoặc bị chặn nhầm.
- Giao dịch liên công ty giữ đúng pháp nhân sở hữu, nguồn dữ liệu và quy tắc ghi nhận.
- Người dùng có nhiều vai trò không thể đổi đơn vị hoặc sửa trường để né quy tắc địa phương.
- Giao dịch batch/API được áp dụng cùng chính sách với thao tác giao diện.

## 11. Quản lý phiên bản, nâng cấp và vòng đời ngoại lệ

Một ngoại lệ được phê duyệt hôm nay không mặc nhiên hợp lệ mãi mãi. Yêu cầu địa phương, quy định, dịch vụ ngoài, phiên bản ERP và mô hình tổ chức có thể thay đổi.

### 11.1. Các sự kiện cần xem xét lại

- Quy định hoặc hướng dẫn chuyên môn thay đổi; phạm vi áp dụng hoặc ngày hiệu lực khác trước.
- ERP nâng phiên bản, thay API, workflow, cấu trúc dữ liệu hoặc cách xử lý chuẩn.
- Localization package được cập nhật và có thể đã đáp ứng nhu cầu trước đây phải tùy biến.
- Dịch vụ ngoài thay SLA, ngừng hỗ trợ, thay schema hoặc thay đổi chi phí.
- Pháp nhân sáp nhập, đổi mô hình, thêm đơn vị hoặc không còn phát sinh giao dịch thuộc ngoại lệ.
- Số lượng giao dịch, lỗi, chi phí hỗ trợ hoặc rủi ro tăng vượt ngưỡng chấp nhận.

### 11.2. Quy trình rà soát

1. Owner rà soát danh mục ngoại lệ theo lịch (ví dụ mỗi năm) và khi có trigger thay đổi.
2. Kiểm tra căn cứ, số giao dịch thực tế, lỗi, thời gian xử lý thủ công, chi phí vận hành và số lần cần can thiệp.
3. Đánh giá phương án mới: quay về template, chuyển sang localization chuẩn, thay dịch vụ ngoài hoặc tiếp tục duy trì.
4. Chạy fit-gap, regression, kiểm thử bảo mật và đối soát dữ liệu liên quan trước khi thay.
5. Xin phê duyệt thay đổi, cập nhật phiên bản và kế hoạch triển khai/rollback.
6. Sau khi loại bỏ, xác nhận không còn giao dịch phụ thuộc, đóng quyền/config/API riêng và lưu hồ sơ lịch sử.

### 11.3. Điều kiện kết thúc ngoại lệ

Một ngoại lệ có thể được đóng khi:

- Căn cứ không còn hiệu lực hoặc nhu cầu nghiệp vụ không còn.
- Template/localization chuẩn đã đáp ứng và được kiểm thử chấp nhận.
- Dữ liệu, giao dịch mở và báo cáo đã được chuyển đổi/đối soát.
- Người dùng đã được đào tạo và quy trình vận hành mới được phê duyệt.
- Code, cấu hình, giao diện và quyền riêng được tắt hoặc gỡ an toàn.
- Chi phí cuối, hợp đồng dịch vụ và trách nhiệm hỗ trợ được chốt.

Đóng ngoại lệ không có nghĩa xóa lịch sử quyết định. Cần giữ phiên bản, lý do, bằng chứng, ngày hiệu lực và người phê duyệt theo chính sách lưu giữ.

## 12. Ví dụ mẫu: từ yêu cầu đến quyết định có bằng chứng

Với LOCAL-01, nhóm dự án có thể tổ chức hồ sơ như sau:

| Bước | Công việc | Bằng chứng đầu ra |
|---|---|---|
| 1. Xác nhận yêu cầu | Chủ tài chính/pháp chế xác định loại chứng từ, pháp nhân và thời điểm áp dụng. | Yêu cầu có nguồn, phạm vi, ngày hiệu lực và chữ ký xác nhận. |
| 2. Fit-gap | Chạy thử cấu hình chuẩn trên phiên bản ERP dự kiến; ghi thao tác và giới hạn. | E-01: phiên bản/môi trường; E-02: cấu hình; E-03: kết quả thử chuẩn. |
| 3. So sánh phương án | Đánh giá cấu hình, tích hợp, tùy biến và thủ công. | Decision record có ưu/nhược, TCO, rủi ro và khuyến nghị. |
| 4. Prototype | Tạo luồng thử trong môi trường không sản xuất; dùng dữ liệu giả lập. | E-04: sơ đồ, cấu hình/prototype và test data. |
| 5. SIT/UAT | Chạy test hợp lệ, thiếu tham chiếu, dịch vụ lỗi, gửi lặp, sai quyền và pháp nhân khác. | E-05: test log, defect log, retest và chữ ký owner. |
| 6. Phê duyệt | Hội đồng kiến trúc và chủ ngân sách xem hồ sơ. | E-06: quyết định, phiên bản ngoại lệ, owner, ngân sách, hạn rà soát. |
| 7. Rollout | Triển khai có kiểm soát tới AP-VN và theo dõi sau go-live. | E-07: release record, smoke test, đối soát và báo cáo hypercare. |

Một bộ hồ sơ **chưa đủ** nếu chỉ có E-04 prototype chạy được. Cần chứng minh yêu cầu có căn cứ, cấu hình chuẩn đã được đánh giá, các trường hợp lỗi được xử lý và chi phí duy trì được chấp thuận.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chấp nhận ngoại lệ vì “đơn vị đã quen cách cũ”. | Template bị phân mảnh và chi phí hỗ trợ tăng. | Yêu cầu bằng chứng về kết quả nghiệp vụ và tác động nếu không đáp ứng. |
| Gọi mọi khác biệt là yêu cầu pháp lý. | Rủi ro diễn giải sai và phát triển quá mức. | Có nguồn, phạm vi, ngày hiệu lực và người chuyên môn xác nhận. |
| Tùy biến trước khi thử cấu hình chuẩn. | Tăng code riêng và khó nâng cấp. | Ghi kết quả fit-gap trên đúng phiên bản và cấu hình dự kiến. |
| Chỉ thử trường hợp thành công. | Không biết hệ thống phản ứng thế nào khi thiếu dữ liệu, timeout hoặc gửi trùng. | Test âm tính, lỗi, quyền, hồi quy và nhiều pháp nhân. |
| Kiểm thử ngoại lệ chỉ ở pháp nhân địa phương. | Quy tắc có thể lan sang các đơn vị khác. | Chạy test xác nhận cả đơn vị áp dụng và không áp dụng. |
| Tính chi phí chỉ đến lúc go-live. | Bỏ sót bảo trì, nâng cấp, license và hỗ trợ. | Lập TCO nhiều năm và xác định ngân sách duy trì. |
| Không có ngày rà soát hoặc điều kiện kết thúc. | Ngoại lệ tồn tại vô thời hạn. | Có owner, trigger, hạn rà soát và kế hoạch sunset. |
| Phụ thuộc vào một cá nhân hiểu code riêng. | Rủi ro vận hành khi nhân sự rời đi. | Bàn giao mã nguồn/tài liệu, quy trình release và năng lực hỗ trợ. |

## 14. Checklist bảo vệ ngoại lệ địa phương

Trước khi trình duyệt ngoại lệ, kiểm tra:

- [ ] Xác định rõ pháp nhân, địa điểm, quy trình, loại giao dịch và người dùng thuộc phạm vi.
- [ ] Có căn cứ và người chuyên môn xác nhận; phân biệt yêu cầu bắt buộc với sở thích hoặc thói quen.
- [ ] Đã ghi rõ template chuẩn đáp ứng phần nào và khoảng cách còn lại là gì.
- [ ] Đã xem xét cấu hình, localization chuẩn, tích hợp, tùy biến và phương án thủ công/hoãn.
- [ ] Có kiến trúc dữ liệu, nguồn có thẩm quyền, định danh, phân quyền, SoD, audit và xử lý lỗi.
- [ ] Có test case thành công, thất bại, timeout, gửi lặp, sai quyền, sai pháp nhân và regression.
- [ ] Có bằng chứng trên phiên bản/môi trường thực tế; phân biệt PASS, FAIL, BLOCKED, NOT RUN và DOC ONLY.
- [ ] TCO bao gồm chi phí ban đầu, vận hành, license/dịch vụ, hỗ trợ, kiểm thử và nâng cấp.
- [ ] Xác định chủ ngân sách, owner kỹ thuật/nghiệp vụ, cấp phê duyệt và cơ chế thay đổi.
- [ ] Có phạm vi áp dụng, ngày hiệu lực, hạn rà soát, trigger và điều kiện loại bỏ ngoại lệ.
- [ ] Đã kiểm tra không ảnh hưởng ngoài ý muốn tới template và các pháp nhân không áp dụng.
- [ ] Hồ sơ, cấu hình, mã nguồn, test log, hướng dẫn và trách nhiệm vận hành được bàn giao.

**Kết quả cần đạt:** một ngoại lệ địa phương chỉ được bảo vệ khi có **căn cứ rõ, khoảng cách với template được chứng minh, phương án kỹ thuật được thử, chi phí vòng đời được chấp thuận và người chịu trách nhiệm được xác định**. Cách làm này giúp rollout nhiều đơn vị giữ được chuẩn chung, đồng thời đáp ứng khác biệt địa phương một cách có kiểm soát và có thể xem xét loại bỏ khi điều kiện thay đổi.
