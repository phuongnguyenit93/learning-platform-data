# Fit-to-standard và cách xác nhận hệ thống chuẩn đáp ứng yêu cầu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **fit-to-standard** trong triển khai ERP, phân biệt khả năng đáp ứng bằng tính năng chuẩn, cấu hình được hỗ trợ, thay đổi quy trình và phát triển mở rộng.
2. Chuyển một nhu cầu nghiệp vụ thành **yêu cầu có tiêu chí chấp nhận và có thể trình diễn** trên phiên bản ERP cụ thể.
3. Tổ chức workshop fit-to-standard có người dùng nghiệp vụ, người có thẩm quyền quyết định, tư vấn giải pháp và IT cùng kiểm chứng bằng dữ liệu, vai trò và các nhánh ngoại lệ.
4. Phân loại từng yêu cầu thành **đã xác nhận đáp ứng, đáp ứng có điều kiện, chưa đủ bằng chứng hoặc có khoảng chênh lệch**, không nhầm tuyên bố của nhà cung cấp với kết quả đã thử.
5. Lập hồ sơ truy vết từ yêu cầu, phiên bản và cấu hình hệ thống chuẩn đến bằng chứng, quyết định fit-gap, SIT/UAT, dữ liệu chuyển đổi và tiêu chí nghiệm thu.
6. Đánh giá chi phí và rủi ro của quyết định dùng chuẩn, đổi quy trình, cấu hình, tích hợp, mở rộng hoặc thay đổi phạm vi.

Bài thuộc chương **Phân tích fit-gap** trong chương trình **ERP_IMPLEMENTATION**: lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Fit-to-standard là gì?

**Fit-to-standard** là cách tiếp cận bắt đầu từ **quy trình và chức năng chuẩn được nhà sản xuất ERP hỗ trợ**, sau đó cùng doanh nghiệp kiểm tra liệu chúng có đáp ứng **mục tiêu, quy tắc và kiểm soát nghiệp vụ cần thiết** hay không. Nhóm dự án ưu tiên cách vận hành dựa trên năng lực chuẩn, chỉ đề xuất điều chỉnh, tích hợp hoặc phát triển thêm khi có khoảng chênh lệch được chứng minh và quyết định phù hợp.

Cách đặt câu hỏi thay đổi:

- Cách tiếp cận thiên về tái tạo hiện trạng: “Phần mềm phải có màn hình, biểu mẫu và từng bước y hệt hệ thống cũ.”
- Cách tiếp cận fit-to-standard: “**Kết quả nghiệp vụ và kiểm soát nào là bắt buộc?** Hệ thống chuẩn xử lý chúng bằng quy trình nào? Khác biệt nào thực sự cần giữ và vì sao?”

**Fit-to-standard không đồng nghĩa với bỏ qua yêu cầu kinh doanh hoặc ép mọi doanh nghiệp dùng quy trình giống nhau.** Một yêu cầu kiểm soát bắt buộc, an toàn dữ liệu, quy định áp dụng hoặc luồng nghiệp vụ tạo giá trị khác biệt cần được kiểm tra nghiêm túc, kể cả khi giải pháp chuẩn chưa hỗ trợ. Cũng không thể coi một thao tác ngoài hệ thống, bản Excel bổ sung hay phát triển tùy biến là “đã đáp ứng chuẩn” nếu chưa được công bố và chấp thuận.

### 1.1. Fit-to-standard khác fit-gap ở điểm nào?

**Fit-to-standard** nhấn mạnh **phương pháp kiểm chứng và ưu tiên tính năng chuẩn**: trình diễn, thử trên cấu hình dự kiến, nhận diện mức phù hợp và điều chỉnh cách vận hành khi hợp lý.

**Fit-gap** là kết quả phân tích đối chiếu giữa **yêu cầu đã xác nhận** và **năng lực thực tế của giải pháp**, tạo danh mục từng yêu cầu đáp ứng, có điều kiện, chưa đủ bằng chứng hoặc còn thiếu, cùng phương án và trách nhiệm quyết định.

Hai hoạt động thường diễn ra trong cùng giai đoạn. Một phiên fit-to-standard tốt phải để lại bằng chứng đủ chắc để đi vào sổ quyết định fit-gap; không chỉ là buổi giới thiệu chức năng.

### 1.2. “Chuẩn” cần định nghĩa cụ thể

Khi nói hệ thống chuẩn đáp ứng, cần ghi rõ **ranh giới sản phẩm được phép sử dụng**:

| Mức năng lực | Ý nghĩa | Cách ghi nhận |
|---|---|---|
| **Chức năng chuẩn sẵn có** | Được hỗ trợ trong bản phát hành, module và giấy phép dự kiến; dùng theo luồng được sản phẩm cung cấp. | Phiên bản, module, thao tác và bằng chứng. |
| **Cấu hình chuẩn được hỗ trợ** | Có thể thiết lập vai trò, quy tắc, workflow, tham số hoặc biểu mẫu bằng khả năng cấu hình có tài liệu/hỗ trợ. | Giá trị cấu hình, trách nhiệm quản trị, giới hạn và cách kiểm thử. |
| **Tích hợp chuẩn/đầu nối được hỗ trợ** | Có sẵn API hoặc connector theo sản phẩm, nhưng phải kiểm tra năng lực luồng nghiệp vụ giữa các hệ thống. | Phạm vi API, phiên bản, quota, cơ chế xử lý lỗi, bằng chứng tích hợp. |
| **Phát triển mở rộng hoặc tùy biến** | Cần mã bổ sung, thay đổi cấu trúc/luồng ngoài khả năng cấu hình chuẩn. | Khoảng chênh lệch được duyệt; thiết kế, chi phí, quyền sở hữu và thử hồi quy. |
| **Thao tác thủ công bên ngoài ERP** | Một người xuất/nhập lại dữ liệu, gửi email hoặc dùng bảng tính để hoàn thành công việc. | Phần không được hệ thống chuẩn tự thực hiện; ghi rủi ro, người xử lý và chi phí. |

Một tính năng là “chuẩn” ở **một phiên bản, gói giấy phép hoặc module** không chứng minh nó hiện diện ở mọi phiên bản và mô hình triển khai. Bằng chứng phải gắn với hệ thống và điều kiện dự kiến ký hợp đồng, triển khai.

## 2. Vì sao cần ưu tiên chuẩn nhưng không được kết luận vội?

Lợi ích tiềm năng của cách tiếp cận chuẩn gồm giảm lượng phát triển riêng, đơn giản hóa vận hành và nâng cấp, dễ dùng tài liệu/đào tạo theo sản phẩm, thuận lợi khi mở rộng quy trình và giảm phụ thuộc mã nguồn tùy biến. Tuy nhiên, các lợi ích này **không tự động xảy ra**: cấu hình phức tạp, đầu nối bên thứ ba hoặc quy trình không phù hợp vẫn có thể tạo gánh nặng.

| Quyết định | Lợi ích có thể đạt | Cần kiểm tra trước khi chốt |
|---|---|---|
| Dùng quy trình chuẩn | Giảm biến thể và phụ thuộc phát triển riêng | Có đáp ứng kết quả, phê duyệt, dữ liệu và ngoại lệ bắt buộc không? |
| Đổi quy trình doanh nghiệp theo chuẩn | Cơ hội bỏ thao tác lặp và phân công rõ | Ai phê duyệt, rủi ro vận hành, đào tạo, tác động vai trò và kiểm soát? |
| Cấu hình chuẩn | Linh hoạt trong phạm vi được hỗ trợ | Có thể kiểm thử, bảo trì và di chuyển cấu hình giữa môi trường không? |
| Tích hợp | Giữ hệ thống chuyên biệt và luồng xuyên bộ phận | Giao dịch lỗi, lặp, trễ, đối soát, quyền và chi phí API thế nào? |
| Tùy biến/mở rộng | Đáp ứng khác biệt tạo giá trị hoặc bắt buộc | Chi phí vòng đời, kiểm thử, nâng cấp, hỗ trợ, dữ liệu và quyền mã nguồn? |
| Tạm hoãn hoặc loại phạm vi | Giảm khối lượng đợt đầu | Có làm đứt quy trình đầu–cuối hay tạo rủi ro kiểm soát không? |

Nguyên tắc: **xác minh nhu cầu trước, kiểm chứng tính năng sau, rồi quyết định phương án**. Không nên “chấm điểm fit” chỉ bằng việc nhà cung cấp nói “có module mua hàng”, vì doanh nghiệp có thể cần quy tắc đặc thù ở bước nhận thiếu, đối chiếu hóa đơn hoặc kiểm soát quyền duyệt.

## 3. Chuyển yêu cầu mơ hồ thành điều kiện có thể kiểm chứng

Một yêu cầu dạng “ERP quản lý mua hàng tốt” không có ranh giới để xác nhận đạt hay không. Nhóm phân tích phải làm rõ:

1. **Mục tiêu nghiệp vụ:** kết quả cần đạt và vấn đề hiện trạng cần giải quyết.
2. **Đối tượng:** pháp nhân, chi nhánh, người dùng, hàng hóa, nhà cung cấp, giao dịch và trạng thái.
3. **Sự kiện kích hoạt:** điều kiện nào bắt đầu quy trình hoặc quyết định.
4. **Quy tắc và ngưỡng:** dữ liệu bắt buộc, cách tính, quyền duyệt, sai lệch chấp nhận được.
5. **Đường đi thuận lợi:** giao dịch đầy đủ được xử lý thế nào.
6. **Ngoại lệ:** thiếu hàng, chênh lệch giá, người duyệt vắng, thiếu dữ liệu, lỗi tích hợp.
7. **Kết quả và bằng chứng:** trạng thái/chứng từ/số dư/log nào phải có.
8. **Điều kiện phi chức năng:** phân quyền, truy vết, hiệu năng, sao lưu, tính sẵn sàng hoặc yêu cầu áp dụng trong phạm vi.

### 3.1. Ví dụ viết lại yêu cầu

| Câu nói ban đầu | Yêu cầu có thể kiểm chứng | Điều kiện xác nhận |
|---|---|---|
| “Phải duyệt mua hàng.” | Yêu cầu mua vượt **50.000.000 VND** phải được vai trò Trưởng bộ phận phê duyệt trước khi tạo đơn mua có hiệu lực, theo chính sách **giả định của tình huống**. | Dưới/ngang/trên ngưỡng; tài khoản đúng và sai quyền; trạng thái, người duyệt và lịch sử quyết định. |
| “Phải đối chiếu hóa đơn.” | Hóa đơn mua phải được kiểm tra với đơn mua và số lượng hàng đã nhận; chênh lệch ngoài quy tắc cho phép phải vào luồng ngoại lệ đã phê duyệt. | Nhận đủ, nhận thiếu, hóa đơn nhiều hơn lượng nhận, hóa đơn giá khác và xử lý được lưu vết. |
| “Kho phải biết ngay đơn được duyệt.” | Khi đơn đủ điều kiện xuất kho, hệ thống đích phải nhận trạng thái và các dòng hàng theo hợp đồng dữ liệu đã xác định, với cơ chế phát hiện giao dịch thất bại. | Truyền thành công; mạng lỗi; retry; trùng thông điệp; đối soát hai phía. |
| “Chỉ cấp quyền đúng người.” | Nhân viên mua hàng được tạo yêu cầu nhưng không có quyền tự duyệt yêu cầu của chính mình nếu quy tắc phân tách nhiệm vụ cấm. | Thử cả quyền được phép và quyền phải bị từ chối, bằng người dùng thực tế tương đương vai trò. |
| “Chạy nhanh.” | Tại tải và điều kiện đo đã thống nhất, thao tác xác nhận có p95 không vượt ngưỡng kinh doanh phê duyệt. | Tập giao dịch đại diện, mức tải, phương pháp đo, báo cáo lỗi và kết quả p95. |

**Các ngưỡng số trong bảng chỉ là ví dụ để học phương pháp.** Không dùng như quy tắc bắt buộc áp dụng chung. Các chính sách, quy định pháp luật và yêu cầu nghiệp vụ thực tế phải được chủ thể có thẩm quyền xác nhận.

### 3.2. Kết nối với khảo sát AS-IS

Kết quả khảo sát hiện trạng nên gồm quy trình thực tế, dữ liệu giao dịch, điểm bàn giao, ngoại lệ, thời gian chờ và sự cố. Khi chuyển sang fit-to-standard:

- Không yêu cầu mô phỏng chính xác mọi email, bảng tính hoặc thao tác hiện tại.
- Hỏi **vì sao** bước đó tồn tại: kiểm soát bắt buộc, quyết định kinh doanh, thói quen hay cách bù lỗi phần mềm cũ?
- Đánh dấu những bước có thể bỏ nếu ERP chuẩn đưa ra **kiểm soát tương đương hoặc tốt hơn**.
- Giữ những ràng buộc thực sự cần thiết, rồi kiểm chứng trên quy trình chuẩn.
- Ghi rõ những thay đổi đối với người dùng, quyền và trách nhiệm bàn giao.

Một bước chờ duyệt có thể được rút ngắn bằng workflow đúng người, nhưng không được xóa một quyền kiểm soát bắt buộc chỉ để có kết quả fit đẹp.

## 4. Chuẩn bị workshop fit-to-standard

Workshop là phiên làm việc có kiểm chứng. Trước mỗi phiên, cần có:

| Đầu vào | Cần chuẩn bị |
|---|---|
| Phạm vi | Chuỗi nghiệp vụ đầu–cuối, đơn vị tổ chức, quy trình, các nhánh và những phần ngoài phạm vi. |
| Danh sách yêu cầu | Mã yêu cầu, ưu tiên, chủ quy trình, điều kiện chấp nhận, hệ thống nguồn/đích liên quan. |
| Phiên bản ERP | Sản phẩm, edition/gói, phiên bản, module, giấy phép, môi trường và cấu hình đang được demo. |
| Dữ liệu mẫu | Mã khách/nhà cung cấp/hàng hóa, tồn, đơn giá, thuế giả định, trạng thái mở, người dùng và ngưỡng duyệt. |
| Người tham gia | Chủ quy trình, key user hai đầu bàn giao, tư vấn giải pháp, IT/tích hợp, chủ dữ liệu, quản lý dự án và bên kiểm soát khi cần. |
| Kịch bản | Đường đi thuận lợi, rẽ nhánh, ngoại lệ, quyền sai, dữ liệu thiếu và kết quả cần đạt. |
| Mẫu ghi bằng chứng | Video/ảnh đã được phép ghi, số chứng từ, phiên bản, cấu hình, kết quả, lỗi, người xác nhận và liên kết yêu cầu. |
| Quy tắc ra quyết định | Ai được kết luận fit, ai duyệt thay đổi quy trình, ai chấp thuận gap/chi phí và khi nào báo cấp trên. |

Trong dự án có nhiều phòng ban, **người dùng hai đầu bàn giao** cần có mặt đúng phiên. Tư vấn ERP có thể giải thích kỹ thuật, nhưng không thay chủ quy trình xác nhận rằng phương án được đề xuất đáp ứng thực tế kinh doanh.

### 4.1. Giới hạn của một hệ thống demo

Một môi trường demo có thể đã chứa custom app, add-on chưa báo giá, dữ liệu được chuẩn bị riêng, quyền quản trị rộng hoặc các bước được “đi đường tắt”. Cần yêu cầu đối tác tuyên bố rõ:

- Tính năng nào là chuẩn và module/giấy phép nào cung cấp.
- Tham số nào đã được cấu hình; có thể triển khai và vận hành bằng công cụ được hỗ trợ không.
- Có ứng dụng/tùy biến ngoài bản chuẩn không.
- Tài khoản demo có quyền nào; quyền thực tế dự định cấp có dùng được không.
- Có dịch vụ/tích hợp giả lập không; kết quả nào chưa được chứng minh trên kết nối thật.
- Giới hạn nào của môi trường demo ảnh hưởng đến kết luận.

**Chỉ nhìn thấy màn hình hoặc thông báo “Success” không đủ để xác nhận nghiệp vụ đầu–cuối đã được ghi nhận đúng.**

## 5. Quy trình workshop fit-to-standard từ đầu đến cuối

~~~mermaid
flowchart TD
    A["Khóa yêu cầu, dữ liệu, vai trò và baseline ERP"] --> B["Demo quy trình chuẩn theo kịch bản"]
    B --> C["Đối chiếu kết quả thực với điều kiện chấp nhận"]
    C --> D{"Đủ bằng chứng?"}
    D -- "Không" --> E["Ghi chưa đủ bằng chứng\nNgười xác minh + thời hạn"]
    D -- "Có" --> F{"Đáp ứng toàn bộ điều kiện?"}
    F -- "Có" --> G["FIT chuẩn/cấu hình\nLưu cấu hình và bằng chứng"]
    F -- "Không" --> H["Ghi gap cụ thể và tác động"]
    H --> I["Đánh giá đổi quy trình, cấu hình,\ntích hợp, mở rộng hoặc phạm vi"]
    I --> J["Chủ quy trình/cấp có thẩm quyền ra quyết định"]
    E --> K["Tái thử/xác minh"]
    J --> K
    G --> L["Đưa vào hồ sơ truy vết, SIT/UAT"]
    K --> L
~~~

Quy trình làm việc đề xuất:

1. **Xác nhận tiêu chí trước khi trình diễn.** Nhóm nghiệp vụ đọc yêu cầu và thống nhất điều gì được coi là đạt. Không đổi tiêu chí ngầm trong lúc demo.
2. **Ghi baseline hệ thống.** Phiên bản, module, quyền, cấu hình, mã dữ liệu, trạng thái trước giao dịch và thành phần ngoài chuẩn phải được ghi.
3. **Chạy kịch bản chuẩn.** Người dùng nghiệp vụ quan sát hoặc thao tác; tư vấn chỉ rõ từng bước và giả định đang áp dụng.
4. **Chạy biến thể và ngoại lệ.** Thử dữ liệu thiếu, đơn không đủ điều kiện, người không có quyền, giao dịch sửa/hủy/trả, chênh lệch và lỗi tích hợp nếu nằm trong phạm vi.
5. **Đối chiếu bằng chứng.** Xem trạng thái/chứng từ nguồn và đích, sổ theo dõi, lịch sử duyệt, dữ liệu tồn/công nợ, log lỗi, quyền truy cập.
6. **Ghi kết luận theo từng yêu cầu.** Đáp ứng ở mức chuẩn nào, thiếu điều kiện nào, còn giả định nào, ai phải xác minh tiếp.
7. **Đưa gap qua quyết định.** Nếu không đáp ứng, phân tích nguyên nhân và phương án; không giao lập trình ngay khi chưa xác nhận yêu cầu.
8. **Chốt và truy vết.** Biên bản có mã yêu cầu, người ký, đường dẫn bằng chứng, phiên bản và trạng thái hành động; chuyển cho thiết kế, SIT/UAT và kế hoạch cutover.

Một workshop hiệu quả không cần ép tất cả yêu cầu phải được kết luận trong một buổi. Các yêu cầu chưa đủ bằng chứng cần được **để mở có người chịu trách nhiệm và hạn xác minh**, thay vì ghi “fit tạm” rồi quên.

## 6. Tình huống xuyên suốt: mua hàng, nhận thiếu và đối chiếu hóa đơn

**Tình huống giả định:** Công ty phân phối Sao Nam dùng một kho **WH-01**. Bộ phận mua hàng đặt **100 chiếc SP-A** từ nhà cung cấp NCC-01 với đơn giá **80.000 VND/chiếc**; **không xét thuế, chiết khấu hoặc phí** trong bài. Nhà cung cấp giao thực tế **95 chiếc**, còn **5 chiếc chưa nhận**. Sau đó nhà cung cấp gửi hóa đơn ghi **100 chiếc**.

Quy tắc nghiệp vụ **do tình huống đặt ra để kiểm chứng**, không phải khẳng định mặc định của Odoo, ERPNext hoặc sản phẩm ERP bất kỳ:

- Kho chỉ xác nhận số lượng **đã nhận thực tế**.
- Kế toán phải kiểm tra hóa đơn với đơn mua và số lượng nhận; phần chênh lệch **5 chiếc** không được tự động coi là đã nhận.
- Khi hóa đơn vượt số lượng thực nhận và chưa có quyết định ngoại lệ, giao dịch không được chuyển sang bước xử lý tài chính cuối cùng theo quy tắc đã duyệt của công ty.
- Có người được chỉ định xử lý chênh lệch, có lịch sử quyết định; vai trò kho không được tự phê duyệt ngoại lệ tài chính.
- Nếu yêu cầu chỉ có thể đáp ứng khi chỉnh workflow hoặc thêm bước xử lý, phải ghi rõ cấu hình/thay đổi đó.

### 6.1. Xây dựng yêu cầu và tiêu chí chấp nhận

| Mã | Yêu cầu | Tiêu chí kiểm chứng |
|---|---|---|
| **P2P-01** | Mua hàng tạo đơn 100 chiếc, 80.000 VND/chiếc. | Đơn mua có đúng mã hàng, số lượng và **giá trị 8.000.000 VND**. |
| **P2P-02** | Kho nhận một phần 95 chiếc. | Chứng từ nhận thể hiện 95; tồn tăng 95 trong kho đã định; số còn chưa nhận là 5. |
| **P2P-03** | Kế toán đối chiếu hóa đơn 100 với lượng nhận 95. | Chênh lệch **5 chiếc**, tương đương **400.000 VND** theo đơn giá giả định, được phát hiện hoặc hiển thị rõ trong cơ chế kiểm soát đã duyệt. |
| **P2P-04** | Giao dịch chênh lệch chưa được xử lý thì không được tiếp tục trái chính sách. | Người không có thẩm quyền không thể vượt kiểm soát; trạng thái lỗi/chờ xử lý và nhật ký được lưu. |
| **P2P-05** | Người có thẩm quyền xử lý ngoại lệ theo lựa chọn hợp lệ. | Có thể ghi nhận chờ giao phần còn thiếu, yêu cầu hóa đơn điều chỉnh hoặc quyết định khác được phê duyệt; hệ thống lưu trạng thái và người ra quyết định. |
| **P2P-06** | Chứng từ mua, nhận hàng và hóa đơn liên kết để đối soát. | Truy ra được mã tham chiếu của cả ba giao dịch và kết quả sau khi xử lý. |

Đặt các phép tính kiểm soát rõ ràng:

\[
V_{\text{đặt mua}}=100\times 80.000=8.000.000\ \text{VND}
\]

\[
V_{\text{theo lượng nhận}}=95\times 80.000=7.600.000\ \text{VND}
\]

\[
\Delta Q=100-95=5\ \text{chiếc},\qquad
\Delta V=5\times 80.000=400.000\ \text{VND}
\]

**Giá trị theo lượng nhận là chỉ tiêu đối chiếu minh họa**, không tự động là số phải trả được hạch toán hay giá trị ghi sổ trong mọi cấu hình ERP. Kết quả kế toán thực tế còn phụ thuộc chính sách chứng từ, đánh giá tồn kho, thuế và các quy tắc đã phê duyệt.

### 6.2. Những bằng chứng bắt buộc

1. **Đơn mua:** mã chứng từ, mặt hàng, số lượng 100, đơn giá 80.000 và trạng thái đã chốt theo quy trình.
2. **Chứng từ nhận:** đúng WH-01, số nhận thực tế 95, số còn chưa nhận và thời điểm nhận; không có nhập kho giả 5 chiếc.
3. **Hóa đơn đầu vào:** ghi 100, có liên kết đến đơn mua và chứng từ nhận hoặc cách đối soát tương đương.
4. **Kiểm soát chênh lệch:** hệ thống hiển thị, chặn hoặc định tuyến ngoại lệ đúng **quy tắc của doanh nghiệp**; ghi rõ phần nào chuẩn, phần nào cấu hình.
5. **Phân quyền:** thử tài khoản người nhận kho, kế toán và người duyệt; kiểm tra cả trường hợp không được phép.
6. **Xử lý ngoại lệ:** người chịu trách nhiệm và bằng chứng quyết định; không tạo chứng từ trùng khi thử lại.
7. **Tác động liên phòng ban:** mua hàng, kho và kế toán có thể theo dõi trạng thái cùng một giao dịch, hoặc có cơ chế đối soát nếu nằm trên hệ thống khác nhau.

**Không được ghi P2P-04 là “FIT chuẩn” chỉ vì phần mềm có nút so khớp hóa đơn.** Phải kiểm thử tình huống hóa đơn vượt lượng nhận và chứng minh quy tắc chặn/định tuyến được cấu hình hợp lệ trong phiên bản, giấy phép và phạm vi dự án đã chọn.

### 6.3. Ghi nhận phát hiện trên một môi trường demo

Giả sử kết quả thử **minh họa**, không phải kết luận về sản phẩm có thật:

| Yêu cầu | Thực tế demo | Phân loại tạm | Hành động tiếp theo |
|---|---|---|---|
| P2P-01 | Đã tạo đơn 100 chiếc, tổng 8.000.000 đúng. | FIT chuẩn **có bằng chứng** | Lưu mã đơn, module, phiên bản. |
| P2P-02 | Nhận được 95 và hệ thống ghi 5 còn lại. | FIT chuẩn **có bằng chứng** | Lưu chứng từ nhận và tồn kho. |
| P2P-03 | Có đối chiếu 95/100 nhưng cần thêm trường hoặc báo cáo để thấy mức chênh lệch. | **Có điều kiện/chưa xác minh đủ** | Kiểm tra cấu hình/báo cáo chuẩn; trình diễn lại. |
| P2P-04 | Tư vấn nói “có thể chặn” nhưng chưa thử tài khoản không có quyền. | **Chưa đủ bằng chứng** | Thử quyền và workflow chặn thực tế. |
| P2P-05 | Chưa có quy tắc xử lý tình huống nhà cung cấp không giao đủ. | **Yêu cầu/quyết định nghiệp vụ đang mở** | Chủ quy trình chốt phương án, sau đó mới đánh giá fit. |
| P2P-06 | Mở được liên kết giữa đơn mua và nhận hàng, chưa kiểm tra liên kết hóa đơn. | **Một phần, chưa đủ bằng chứng** | Chạy hết quy trình và đối chiếu. |

Trong bảng này, **“một phần” và “có điều kiện” không phải trạng thái hoàn tất**. Chỉ chốt FIT khi mọi điều kiện bắt buộc đã được kiểm chứng; nếu phát sinh gap, đưa qua sổ quyết định và thử lại sau khi xử lý.

## 7. Ma trận phân loại fit, gap và bằng chứng

Không có hệ phân loại áp dụng bắt buộc cho mọi dự án; nhóm triển khai có thể quy định các mã trạng thái, nhưng phải dùng **nhất quán**. Một bộ mã thực tế:

| Trạng thái | Khi nào dùng | Được phép báo “đáp ứng” chưa? |
|---|---|---|
| **FIT-STD** | Hệ thống chuẩn đã đáp ứng tất cả tiêu chí quan trọng trên bản đã xác nhận, bằng chứng có thể xem lại. | **Có**, trong phạm vi và giả định đã ghi. |
| **FIT-CFG** | Đạt sau cấu hình được sản phẩm hỗ trợ; cấu hình đã được thử và lưu. | **Có**, kèm điều kiện cấu hình và quản trị. |
| **FIT-PROC** | Có thể đạt khi doanh nghiệp đồng ý đổi quy trình theo chuẩn; thay đổi đã được phê duyệt và kịch bản đã thử. | **Có điều kiện** cho tới khi thay đổi được quyết định, đào tạo và thử đầy đủ. |
| **GAP** | Có yêu cầu đã xác nhận nhưng năng lực được trình diễn chưa đáp ứng; phương án chưa được chốt. | **Chưa**. |
| **UNVERIFIED** | Thiếu demo, thiếu dữ liệu/role/module hoặc bằng chứng chưa bao quát ngoại lệ. | **Chưa**. |
| **OUT-OF-SCOPE/DEFERRED** | Được cấp có thẩm quyền loại khỏi đợt hoặc hoãn theo quyết định quản trị. | **Không tính là đáp ứng**; phải nêu mốc hoặc rủi ro còn lại. |

Chỉ dùng FIT-PROC sau khi rõ **phần nào được đổi ở doanh nghiệp** và người có quyền quyết định đã chấp thuận. Với yêu cầu buộc thêm tích hợp hoặc extension, không đánh dấu FIT-STD/FIT-CFG vì giải pháp cuối cùng có thể đáp ứng nhưng **không còn thuần chuẩn**.

### 7.1. Mức độ tin cậy của bằng chứng

Có thể ghi cấp độ bằng chứng thay vì chỉ một chữ “Yes”:

1. **Tuyên bố/slide:** nhà cung cấp nói có khả năng, chưa chứng minh.
2. **Tài liệu sản phẩm có phiên bản:** có mô tả hành vi, phạm vi module/gói và giới hạn, chưa thử theo tình huống.
3. **Demo có ghi dữ liệu và cấu hình:** chạy được một đường đi trên môi trường xác định.
4. **Thử bao quát vai trò và ngoại lệ:** có bằng chứng thực tế cho các tiêu chí chấp nhận liên quan.
5. **Được tái kiểm tra trên cấu hình dự kiến triển khai:** điều kiện dữ liệu, tích hợp và phân quyền đại diện; chủ nghiệp vụ xác nhận.

Thứ tự trên là **thang tham khảo** để điều phối. Các dự án có thể yêu cầu mức bằng chứng khác nhau tùy mức độ rủi ro. Demo fit-to-standard **không thay thế** kiểm thử tích hợp (SIT), kiểm thử chấp nhận người dùng (UAT), kiểm thử hiệu năng hoặc nghiệm thu go-live.

## 8. Hồ sơ truy vết yêu cầu – bằng chứng – quyết định

Mỗi yêu cầu phải có mã riêng, tránh ghi “đã demo thành công phần mua hàng” rồi không biết cụ thể yêu cầu nào được kiểm chứng.

| Trường | Cách ghi |
|---|---|
| **Requirement ID** | Ví dụ P2P-04, duy nhất và bám phạm vi. |
| **Chủ nghiệp vụ/đơn vị** | Người quyết định chính sách và người xác nhận kết quả. |
| **Mức ưu tiên và tính bắt buộc** | Bắt buộc vì kiểm soát/quy định, quan trọng, mong muốn; lý do ưu tiên. |
| **Bản mô tả và tiêu chí chấp nhận** | Đầu vào, điều kiện, kết quả, ngoại lệ, các trường dữ liệu và quyền. |
| **Phạm vi trình diễn** | Sản phẩm, phiên bản, module, gói, môi trường, cấu hình, các add-on. |
| **Scenario/Test ID** | Kịch bản cụ thể, mã giao dịch và dữ liệu đã dùng. |
| **Kết quả thực tế** | Trạng thái/chứng từ/log và sai lệch đối với điều kiện dự kiến. |
| **Bằng chứng** | Đường dẫn biên bản, ảnh/log đã che bí mật, cấu hình, người quan sát và ngày thử. |
| **Trạng thái fit-gap** | FIT-STD, FIT-CFG, FIT-PROC, GAP, UNVERIFIED hoặc DEFERRED. |
| **Nguyên nhân gap/điều kiện mở** | Điều gì thiếu, vì sao chưa đạt, phụ thuộc phần mềm hay quy trình. |
| **Phương án và tác động** | Cấu hình/đổi quy trình/tích hợp/extension; chi phí, dữ liệu, nâng cấp, an toàn. |
| **Quyết định và người duyệt** | Người có thẩm quyền, ngày quyết định, phạm vi chấp nhận và lý do. |
| **Hồ sơ kiểm thử tiếp theo** | Link sang SIT/UAT, dữ liệu chuyển đổi, kiểm soát cutover và tiêu chí nghiệm thu. |

### 8.1. Ví dụ một bản ghi hoàn chỉnh (giả định)

~~~yaml
requirement_id: P2P-04
business_owner: Chu_quy_trinh_mua_hang
statement: Chan_xu_ly_hoa_don_chua_giai_quyet_chenh_lech
acceptance:
  - Hoa_don_100_va_nhan_95_phai_vao_luong_ngoai_le
  - Nguoi_khong_co_quyen_khong_duoc_vuot_kiem_soat
  - Luu_trang_thai_va_lich_su_quyet_dinh
erp_baseline:
  product: ERP_DANG_DANH_GIA
  version: PHIEN_BAN_DA_GHI
  modules: [mua_hang, kho, ke_toan]
  configuration_ref: CFG-P2P-04
scenario_id: TC-P2P-04-02
evidence_ref: EVID-P2P-04-02
observed: Chua_chay_tinh_huong_tu_choi_quyen
fit_status: UNVERIFIED
gap_owner: Tu_van_giai_phap_va_IT
action: Thu_lai_voi_vai_tro_bi_han_che
due_date: CAN_XAC_NHAN
decision: CHUA_KET_LUAN
~~~

Bảng YAML trên chỉ là **mẫu dữ liệu minh họa cho hồ sơ quyết định**, không phải cấu hình chuẩn của ERP, và không được nhập vào hệ thống thật khi chưa chỉnh sửa. Tài liệu nên cho phép truy ngược **từ quyết định đến yêu cầu và bằng chứng**, cũng như từ test thất bại về đúng điểm chênh lệch.

## 9. Xử lý gap theo thứ tự phương án

Khi có gap, đừng chuyển thẳng yêu cầu cho nhóm lập trình. Hãy phân tích nguyên nhân và đánh giá theo một chuỗi có kiểm soát:

### 9.1. Bước 1 – xác nhận gap là thật

- Tiêu chí đã thống nhất hay còn mơ hồ?
- Có đang dùng đúng phiên bản, module, giấy phép và quyền?
- Tính năng có nằm ở quy trình chuẩn khác với thói quen hiện tại không?
- Demo có thiếu dữ liệu nền hoặc cấu hình mà sản phẩm hỗ trợ không?
- Cần xác minh thêm với tài liệu nhà sản xuất, đối tác hoặc chuyên gia nghiệp vụ không?

Nếu thiếu bằng chứng thì trạng thái đúng là **UNVERIFIED**, không gán GAP hoặc FIT theo cảm tính.

### 9.2. Bước 2 – đánh giá các lựa chọn

| Phương án | Câu hỏi quyết định | Tác động cần xem |
|---|---|---|
| **Dùng đúng chuẩn** | Năng lực thực tế đã đáp ứng yêu cầu chưa? | Quy trình, hướng dẫn, đào tạo, nghiệm thu. |
| **Điều chỉnh quy trình theo chuẩn** | Bước hiện tại có bắt buộc về kiểm soát/giá trị không? | Trách nhiệm, phân tách quyền, truyền thông và quản lý thay đổi. |
| **Cấu hình chuẩn** | Hệ thống có tham số/workflow được hỗ trợ để đạt yêu cầu không? | Kiểm thử quyền, tính nhất quán môi trường, cấu hình khi nâng cấp. |
| **Tích hợp được hỗ trợ** | Yêu cầu cần dữ liệu/hành động từ hệ thống ngoài? | API, định danh, retry, giao dịch trùng, theo dõi lỗi, đối soát và chi phí. |
| **Extension/tùy biến** | Có yêu cầu bắt buộc nào không thể đạt bằng những lựa chọn trên? | Thiết kế, mã nguồn, quyền sở hữu, bảo trì, kiểm thử hồi quy, nâng cấp và bảo mật. |
| **Thủ công có kiểm soát trong giai đoạn chuyển tiếp** | Có được chấp nhận trong thời gian giới hạn không? | Công sức, sai sót, audit trail, SLA, trách nhiệm đối soát và ngày loại bỏ. |
| **Điều chỉnh phạm vi/lộ trình** | Có thể hoãn hợp lệ mà vẫn giữ được quy trình trọng yếu? | Go-live, kiểm soát, dữ liệu mở, chi phí vận hành hai hệ thống. |

Tùy biến có thể là quyết định hợp lý nếu lợi ích hoặc yêu cầu bắt buộc vượt rủi ro. Mục tiêu fit-to-standard là **minh bạch hóa lý do và bằng chứng**, không cấm mọi phát triển thêm.

### 9.3. Bước 3 – phân loại quyết định theo thẩm quyền

- **Chủ quy trình:** duyệt mức đáp ứng nghiệp vụ, thay đổi quy tắc/quy trình, ngoại lệ được chấp nhận.
- **IT/kiến trúc/bảo mật:** đánh giá tác động kỹ thuật, tích hợp, truy cập, dữ liệu, vận hành và nâng cấp.
- **Quản lý dự án:** quản lý công sức, phụ thuộc, mốc thử lại, yêu cầu thay đổi.
- **Ban chỉ đạo/nhà bảo trợ:** quyết định vượt ngưỡng thay đổi phạm vi, ngân sách, tiến độ hoặc mức rủi ro theo cơ chế đã phê duyệt.
- **Đối tác triển khai:** trình bày năng lực và phương án, cung cấp bằng chứng kỹ thuật, triển khai theo quyết định được chấp nhận.

Đối tác không nên tự kết luận nghiệp vụ “không cần nữa” chỉ vì hệ thống chuẩn không hỗ trợ, và người dùng cũng không nên tự yêu cầu mã riêng khi chưa đánh giá giải pháp chuẩn.

## 10. Đừng bỏ qua dữ liệu, phân quyền và tích hợp khi xác nhận FIT

Một quy trình có thể chạy tốt trên dữ liệu mẫu lý tưởng nhưng không hoạt động khi doanh nghiệp chuyển dữ liệu thật hoặc dùng các hệ thống hiện hữu.

### 10.1. Dữ liệu và di chuyển

Kiểm tra:

- Danh mục **khách hàng, nhà cung cấp, vật tư, kho, đơn vị tính, mã công ty/chi nhánh** có thể ánh xạ đúng không?
- Đơn mua đang mở, hàng đã nhận một phần, hóa đơn đang chờ và số dư/công nợ có thể đưa vào đúng trạng thái không?
- Có đối soát được **số lượng, giá trị, quan hệ chứng từ và trạng thái**, thay vì chỉ số dòng nhập?
- Nếu hệ thống chuẩn yêu cầu trường dữ liệu mới, ai làm sạch và ai sở hữu trường đó?
- Mã lỗi import có thể giải thích, sửa và thử lại mà không sinh dữ liệu trùng không?

Một FIT trên dữ liệu mới tạo **không tự bảo đảm** công việc di chuyển dữ liệu mở đạt. Cần đưa yêu cầu liên quan vào kế hoạch migration và thử nhiều lần.

### 10.2. Phân quyền và kiểm soát

Kiểm tra cả hai chiều:

- Người hợp lệ **thực hiện được** giao dịch.
- Người không có thẩm quyền **không thực hiện được** thay đổi hoặc phê duyệt bị cấm.

Xác minh luồng ủy quyền, phê duyệt thay thế, phân tách nhiệm vụ, nhật ký chỉnh sửa và dữ liệu nhìn thấy theo công ty/kho/chi nhánh. Chỉ demo bằng tài khoản administrator không thể chứng minh yêu cầu phân quyền của người dùng thật.

### 10.3. Tích hợp và luồng liên phòng ban

Nếu ERP nhận hoặc gửi dữ liệu qua CRM, WMS, ngân hàng, nhà vận chuyển hay hệ thống hóa đơn điện tử, cần kiểm tra:

1. Định nghĩa sự kiện nghiệp vụ và hợp đồng dữ liệu.
2. Định danh giao dịch giữa hai hệ thống và khả năng truy vết.
3. Lỗi mạng, dữ liệu sai, thông điệp lặp, gửi lại, xử lý idempotency và hàng đợi lỗi.
4. Độ trễ cho phép, giới hạn API và yêu cầu giám sát.
5. Cách đối soát dữ liệu khi hai hệ thống tạm lệch.
6. Ai chịu trách nhiệm khi lỗi ở ranh giới hệ thống và ai chấp thuận kết quả.

Một API có tài liệu hoặc demo trả HTTP thành công không đủ chứng minh nghiệp vụ đã hoàn tất bên đích. Cần thử luồng và điều kiện kiểm soát đã được xác định.

### 10.4. Yêu cầu phi chức năng

Tách yêu cầu về **hiệu năng, sẵn sàng, phục hồi, an toàn, quyền truy cập, tính truy vết, khả năng mở rộng và duy trì** thành tiêu chí có thể kiểm tra. Workshop fit-to-standard có thể xác nhận thiết kế hoặc tài liệu cho những yêu cầu này, nhưng cần kiểm thử hiệu năng, an ninh hoặc phục hồi chuyên biệt khi rủi ro yêu cầu.

## 11. Đánh giá tác động của từng phương án gap

Một phương án giải quyết gap phải được xem xét trên vòng đời ERP, không chỉ số ngày cấu hình trước go-live:

| Chiều tác động | Câu hỏi nên trả lời |
|---|---|
| **Lợi ích nghiệp vụ** | Rút thời gian, giảm sai lệch, đáp ứng kiểm soát hoặc yêu cầu bắt buộc ở mức nào? |
| **Công sức triển khai** | Ai phân tích, cấu hình, phát triển, viết tài liệu, kiểm thử và đào tạo? |
| **Dữ liệu** | Cần thêm trường, sửa mapping, chuyển dữ liệu mở hoặc đối soát khác không? |
| **Tích hợp** | Có ảnh hưởng API, sự kiện, màn hình hoặc hệ thống vệ tinh không? |
| **Phân quyền** | Vai trò và phê duyệt nào đổi; có xung đột trách nhiệm không? |
| **Vận hành** | Ai theo dõi lỗi, sửa dữ liệu, quản lý tham số và tiếp nhận hỗ trợ? |
| **Nâng cấp** | Có phụ thuộc điểm mở rộng được nhà sản xuất hỗ trợ không; chi phí hồi quy thế nào? |
| **Chi phí vòng đời** | Giấy phép, nguồn lực, hạ tầng, API, bảo trì, hỗ trợ và thay đổi về sau ra sao? |
| **Tiến độ và phụ thuộc** | Phương án nào chặn SIT/UAT, migration, cutover hoặc các đợt sau? |
| **Rủi ro chưa giải quyết** | Có điều kiện gì phải được chấp thuận trước khi quyết định go-live? |

Ví dụ minh họa: một gap có hai cách giải quyết. **A** dùng workflow cấu hình với 3 ngày cấu hình và 2 ngày kiểm thử; **B** phát triển extension với 8 ngày lập trình, 5 ngày kiểm thử và 2 ngày tài liệu/đào tạo. Công sức ban đầu lần lượt **5** và **15 ngày công**. Chỉ riêng các số giả định đó **chưa đủ** để luôn chọn A: còn phải biết A có đáp ứng kiểm soát, chi phí vận hành và giới hạn chức năng không. Ngược lại, dù B tạo màn hình đúng mong muốn, vẫn phải tính công sức bảo trì và kiểm thử nâng cấp.

## 12. Đưa kết quả fit-to-standard vào SIT, UAT và nghiệm thu

Kết luận FIT từ workshop là **đầu vào cho kiểm thử chính thức**:

| Kết luận workshop | Điều phải làm tiếp |
|---|---|
| FIT-STD | Cấu hình và dữ liệu đúng baseline; đưa kịch bản đã xác nhận vào danh sách regression/SIT/UAT theo mức rủi ro. |
| FIT-CFG | Lưu tham số và quyền, chuyển cấu hình sang môi trường thử, kiểm tra giao dịch và kiểm soát lại. |
| FIT-PROC | Có quy trình đích được duyệt, tài liệu đào tạo, vai trò mới và UAT trên cách làm mới. |
| GAP được giải quyết bằng tích hợp | Có thiết kế API, SIT thành công/thất bại/retry, đối soát và chủ hệ thống xác nhận. |
| GAP được giải quyết bằng extension | Có mã được quản lý, tài liệu, phân quyền, kiểm thử chức năng/hồi quy và quyền vận hành/bảo trì. |
| UNVERIFIED | Có người, hạn xác minh và tiêu chí không được chuyển sang trạng thái đạt khi thiếu bằng chứng. |
| DEFERRED | Có quyết định phạm vi, rủi ro và phương án vận hành chuyển tiếp nếu cần. |

**SIT (System Integration Testing)** xác minh các thành phần/hệ thống trao đổi đúng dữ liệu và trạng thái. **UAT (User Acceptance Testing)** là lúc người dùng/chủ quy trình xác nhận quy trình nghiệp vụ đầu–cuối đáp ứng yêu cầu trong phạm vi đã duyệt, gồm ngoại lệ. Việc ghi FIT trong workshop không tự động đồng nghĩa đã hoàn tất UAT hoặc được phép go-live.

### 12.1. Khóa baseline và quản lý thay đổi

Sau khi chốt fit-gap, dự án cần biết **yêu cầu phiên bản nào đã được chấp nhận trên cấu hình nào**. Nếu nâng phiên bản ERP, đổi module, sửa workflow hoặc thay phương án tích hợp, phải đánh giá lại yêu cầu và bằng chứng chịu ảnh hưởng; có thể cần chạy kiểm thử hồi quy.

Dùng mã liên kết ổn định:

~~~text
Business requirement: P2P-04
   |
   +--> Workshop demo: DEMO-P2P-04-01
   |       +--> ERP version, modules, configuration
   |       +--> Observed result, evidence
   |
   +--> Fit-gap decision: DEC-P2P-04-01
   |       +--> Accepted option and owner
   |       +--> Residual risks / conditions
   |
   +--> Build/configuration: CFG-P2P-04
   +--> SIT case: SIT-P2P-04-02
   +--> UAT case: UAT-P2P-04-03
   +--> Cutover check: CUT-P2P-04-01
~~~

Nếu sau này xuất hiện lỗi UAT ở bước phân quyền, có thể truy lại yêu cầu, video thử, quyết định cấu hình và người phê duyệt. Đây là cơ sở quản trị thay đổi và nghiệm thu có bằng chứng.

## 13. Những sai lầm thường gặp

**Sai lầm 1: Nhà cung cấp đánh dấu “Yes” theo tên module.**  
Module mua hàng không đủ chứng minh đối chiếu 3 chứng từ, xử lý nhận thiếu hoặc quyền ngoại lệ. Yêu cầu chạy đúng kịch bản và lưu kết quả.

**Sai lầm 2: Gọi tất cả khả năng có thể cấu hình là “có sẵn, khỏi làm”.**  
Cấu hình có thể cần thiết kế, thử, tài liệu, quản trị và vẫn phát sinh rủi ro khi đổi phiên bản. Phải ghi điều kiện FIT-CFG và công sức tương ứng.

**Sai lầm 3: Demo bằng admin rồi nghiệm thu quyền.**  
Phải thử người được phép và người bị cấm; kết quả bằng administrator không đại diện cho quyền người dùng thực.

**Sai lầm 4: Chỉ chạy đường đi thuận lợi.**  
Các điểm gây sai lệch thường nằm ở hàng nhận thiếu, hóa đơn chênh, dữ liệu nguồn sai, đổi trạng thái, hoàn trả hoặc lỗi tích hợp.

**Sai lầm 5: Định nghĩa yêu cầu là bản sao màn hình cũ.**  
Mục tiêu cần là đầu ra và kiểm soát nghiệp vụ. Nếu chuẩn đạt bằng cách hợp lý khác, hãy đánh giá khả năng đổi quy trình.

**Sai lầm 6: Ghi “FIT” cho một lời hứa trên roadmap.**  
Tính năng chưa có trong bản/giấy phép dự kiến hoặc chưa thử phải có điều kiện, người xác minh và rủi ro. Không dùng lời hứa chưa kiểm chứng để vượt yêu cầu bắt buộc.

**Sai lầm 7: Phát triển tùy biến ngay khi thấy gap.**  
Cần đánh giá dùng chuẩn, đổi quy trình, cấu hình và tích hợp trước; phê duyệt tác động nâng cấp và chi phí vòng đời.

**Sai lầm 8: Xem demo thành công là hoàn thành toàn bộ triển khai.**  
Chuyển dữ liệu mở, phân quyền thật, tích hợp, SIT/UAT, cutover và hỗ trợ vẫn phải được thiết kế và nghiệm thu.

**Sai lầm 9: Không có chủ quyết định.**  
Tư vấn không thể tự bỏ yêu cầu kiểm soát; IT không thể tự ký nghiệm thu quy tắc tài chính. Cần phân rõ chủ quy trình và thẩm quyền phê duyệt.

## 14. Bài tập thực hành: phân loại kết quả fit-to-standard

### Đề bài

Doanh nghiệp giả định tổ chức workshop trên một ERP có **phiên bản và giấy phép đã được ghi**. Nhóm mua hàng có bốn yêu cầu, kết quả thử như sau:

| Mã | Yêu cầu | Bằng chứng thu được |
|---|---|---|
| **R-01** | Tạo đơn mua với 20 sản phẩm, mỗi sản phẩm 150.000 VND. | Người dùng mua hàng đã tạo đơn, tổng đúng **3.000.000 VND**, có mã đơn và trạng thái theo yêu cầu; không có thành phần ngoài chuẩn. |
| **R-02** | Với đơn trên 25.000.000 VND, chỉ trưởng bộ phận được duyệt. | Môi trường đã cấu hình ngưỡng 25.000.000; người có quyền duyệt được; **chưa** thử người không có quyền. |
| **R-03** | Thông tin đơn được đồng bộ sang WMS và không sinh lệnh trùng khi gửi lại sau lỗi mạng. | Đối tác trình bày tài liệu API; chưa kết nối WMS, chưa thử retry hay đối soát. |
| **R-04** | Đơn thiếu chứng từ bắt buộc phải bị trả lại kèm mã lý do. | Hệ thống demo đã dùng **một extension do đối tác phát triển**, kèm giao diện xử lý mã lý do; chưa đối chiếu khả năng cấu hình chuẩn. |

Yêu cầu:

1. Phân loại từng mục bằng các trạng thái đã học, chỉ rõ **điều kiện còn thiếu**.
2. Tính tổng đơn R-01 và giải thích vì sao phép tính đúng **chưa đủ** để kết luận toàn quy trình mua hàng phù hợp.
3. Đề xuất tối thiểu **năm hành động/kiểm thử tiếp theo** và vai trò chịu trách nhiệm.
4. Với R-04, liệt kê ít nhất ba yếu tố cần làm rõ trước khi chấp nhận extension.

### Tự đối chiếu

| Mã | Kết luận đề xuất | Lý do và hành động |
|---|---|---|
| **R-01** | **FIT-STD** trong đúng phạm vi đơn mua đã thử. | Có giao dịch, tổng tiền và bằng chứng; chưa chứng minh khâu nhận hàng, hóa đơn hoặc luồng ngoại lệ. |
| **R-02** | **UNVERIFIED** đối với điều kiện phân quyền đầy đủ; có dấu hiệu cấu hình chuẩn phù hợp. | Phải thử người không có quyền, giá trị bằng và dưới ngưỡng, ủy quyền thay thế nếu yêu cầu. Nếu đạt bằng cấu hình được hỗ trợ, chuyển thành **FIT-CFG**. |
| **R-03** | **UNVERIFIED**, chưa được coi là tích hợp đạt. | Cần môi trường WMS đại diện, thử dữ liệu, lỗi mạng, retry, chống trùng và đối soát; nếu phải xây connector, ghi giải pháp tích hợp và công sức riêng. |
| **R-04** | **Không phải FIT-STD**. Cần xác minh gap và lựa chọn giải pháp. | Extension hiện hữu chỉ chứng minh một phương án có thể đáp ứng; kiểm tra cấu hình chuẩn trước khi quyết định duy trì/tự phát triển, cùng quyền mã và rủi ro nâng cấp. |

Giá trị R-01:

\[
20\times150.000=3.000.000\ \text{VND}
\]

Kết quả đúng chỉ chứng minh **yêu cầu tạo đơn và tính tổng trong dữ kiện đã thử**. Nó chưa chứng minh hệ thống có thể nhận một phần, đối chiếu hóa đơn, phân quyền đầy đủ, chuyển dữ liệu và tích hợp.

Hành động tiếp theo có thể gồm: key user chạy ca biên của R-02; IT/bảo mật kiểm tra quyền; chủ quy trình chốt điều kiện ủy quyền; đội tích hợp dựng WMS test và thử retry; đối tác cung cấp phiên bản/module/API; chủ dữ liệu chuẩn bị bộ mã hàng/nhà cung cấp; kiến trúc sư đánh giá extension R-04; quản lý dự án mở các mục UNVERIFIED có hạn xử lý; chủ quy trình duyệt phương án cuối cùng.

Trước khi chấp nhận extension R-04, cần xem: khả năng thay bằng cấu hình chuẩn; **quyền sở hữu và bảo trì mã**, dependency và giấy phép; tác động khi nâng cấp ERP; kiểm thử quyền và lưu vết; chi phí phát triển/bảo trì; khả năng chuyển giao cho đội vận hành. Tất cả chỉ là đề xuất đánh giá, chưa phải quyết định hợp đồng.

## 15. Checklist kết thúc một phiên fit-to-standard

Trước khi chủ trì workshop xác nhận biên bản, kiểm tra:

1. **Phạm vi:** quy trình và các biến thể, phòng ban, hệ thống, phiên bản và module được ghi rõ chưa?
2. **Yêu cầu:** mỗi yêu cầu có ID, chủ nghiệp vụ, độ ưu tiên và điều kiện chấp nhận cụ thể chưa?
3. **Dữ liệu:** thông tin mẫu, dữ liệu chủ, trạng thái mở và đơn vị tính phản ánh tình huống đủ thực tế chưa?
4. **Kịch bản:** đã thử nhánh thuận lợi, ca biên, ngoại lệ, trả lại, phân quyền và giao dịch lỗi liên quan chưa?
5. **Tính chuẩn:** nhà cung cấp đã công khai module, cấu hình, add-on, extension hoặc bước thủ công dùng trong demo chưa?
6. **Bằng chứng:** có mã giao dịch, kết quả thực tế, cấu hình/phiên bản, log/ảnh phù hợp và đường dẫn lưu chưa?
7. **Phân loại:** FIT, GAP, UNVERIFIED, FIT-PROC và DEFERRED có được dùng nhất quán không?
8. **Người xác nhận:** chủ quy trình và đại diện phòng ban liên quan có xem kết quả và ký đúng thẩm quyền chưa?
9. **Quyết định gap:** phương án có nêu lợi ích, chi phí, dữ liệu, quyền, tích hợp, nâng cấp và rủi ro không?
10. **Truy vết:** từng quyết định đã liên kết với yêu cầu, cấu hình, test SIT/UAT, migration và cutover chưa?
11. **Việc chưa rõ:** mọi thiếu bằng chứng có người xử lý, hạn, thử nghiệm tiếp theo và điều kiện quyết định không?
12. **Quản trị thay đổi:** nếu baseline/version hoặc chính sách thay đổi, có cơ chế xác định yêu cầu phải thử lại không?

## Ghi nhớ

**Fit-to-standard là xác nhận bằng bằng chứng rằng hệ thống ERP chuẩn và cấu hình được hỗ trợ có thể đáp ứng mục tiêu nghiệp vụ, dữ liệu, quyền và kiểm soát theo phạm vi đã duyệt.** Trọng tâm không phải sao chép từng thao tác cũ, mà là hiểu yêu cầu thực, thử đường đi thuận lợi và ngoại lệ trên môi trường xác định, ghi lại mức đáp ứng và đưa gap qua quyết định có thẩm quyền. Một lời hứa của nhà cung cấp, tên module hay màn hình demo không tự đủ để đánh dấu FIT. Kết quả fit-to-standard phải được truy vết đến **thiết kế TO-BE, cấu hình/tích hợp, dữ liệu, SIT/UAT và nghiệm thu**, để dự án ERP vận hành được sau go-live và có thể bảo trì, mở rộng theo lộ trình.
