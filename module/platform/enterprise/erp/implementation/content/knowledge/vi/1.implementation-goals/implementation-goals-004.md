# Xác định các hệ thống được thay thế, giữ lại hoặc tích hợp

## 1. Mục tiêu học tập và bối cảnh

Triển khai ERP không chỉ là cài đặt một phần mềm mới. Doanh nghiệp đang quyết định **quy trình nào chuyển sang ERP, ứng dụng nào tiếp tục hoạt động và dữ liệu sẽ đi qua những ranh giới hệ thống nào**. Quyết định này chi phối phạm vi dự án, ngân sách, phương án di chuyển dữ liệu, tích hợp, phân quyền, kiểm thử liên phòng ban và kế hoạch chuyển đổi sang vận hành thực tế.

Sau bài học, người học có thể:

- Lập danh mục hệ thống hiện tại và liên kết từng hệ thống với quy trình, dữ liệu, người phụ trách và các hệ thống phụ thuộc.
- Phân biệt ba phương án: **thay thế**, **giữ lại độc lập**, **giữ lại và tích hợp**; nhận diện trường hợp cần vận hành song song trong giai đoạn chuyển tiếp.
- Đánh giá phương án dựa trên mục tiêu triển khai ERP, rủi ro nghiệp vụ, khả năng kỹ thuật, dữ liệu, chi phí và thời hạn.
- Tạo ma trận quyết định hệ thống đích, xác định quyền sở hữu dữ liệu và chuyển quyết định thành công việc tích hợp, di chuyển dữ liệu, phân quyền, kiểm thử và nghiệm thu.

Đây là một nội dung thuộc giai đoạn **xác định mục tiêu triển khai**. Kết quả phải đủ cụ thể để các nhóm lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*), thiết kế tích hợp và lập kế hoạch chuyển đổi có thể sử dụng ngay; danh sách tên phần mềm đơn thuần chưa phải một kết quả đạt yêu cầu.

## 2. Ba phương án xử lý hệ thống hiện hữu

Một hệ thống hiện tại có thể đang đảm nhiệm nhiều chức năng. Vì vậy, cần đánh giá **theo năng lực nghiệp vụ và luồng dữ liệu**, rồi mới kết luận về số phận của cả ứng dụng.

| Phương án | Ý nghĩa tại trạng thái đích (*to-be*) | Khi nào thường phù hợp | Hệ quả phải lập kế hoạch |
|---|---|---|---|
| **Thay thế** (*replace/retire*) | ERP hoặc một giải pháp đích đảm nhận chức năng của hệ thống cũ; hệ thống cũ dừng xử lý giao dịch mới sau thời điểm chuyển đổi. | ERP đáp ứng đủ nghiệp vụ và kiểm soát cần thiết; việc duy trì ứng dụng cũ tạo trùng lặp hoặc tốn kém. | Khảo sát chênh lệch, di chuyển số dư và dữ liệu cần thiết, đối soát, đào tạo, lưu trữ lịch sử và đóng hệ thống cũ. |
| **Giữ lại độc lập** (*retain standalone*) | Ứng dụng tiếp tục hoạt động và không có luồng trao đổi dữ liệu nghiệp vụ nằm trong phạm vi ERP. | Ứng dụng phục vụ phạm vi khác, không phát sinh phụ thuộc dữ liệu hoặc giao dịch cần đồng bộ. | Ghi nhận ranh giới phạm vi, chủ sở hữu, vận hành, bảo mật và kiểm tra các phụ thuộc gián tiếp. |
| **Giữ lại và tích hợp** (*retain and integrate*) | Ứng dụng vẫn thực hiện phần nghiệp vụ chuyên biệt, đồng thời trao đổi dữ liệu/giao dịch với ERP qua giao diện được kiểm soát. | Ứng dụng có lợi thế chuyên sâu hoặc phải duy trì, trong khi ERP cần dữ liệu hay kết quả xử lý từ ứng dụng đó. | Thiết kế hợp đồng giao tiếp, ánh xạ dữ liệu, quyền truy cập, xử lý lỗi, đối soát, kiểm thử đầu cuối và giám sát vận hành. |

**Vận hành song song** và **ngừng theo giai đoạn** là thuộc tính của **lộ trình chuyển tiếp**, không phải một phương án trạng thái đích thứ tư. Ví dụ, một WMS cũ có thể tiếp tục chạy ở kho A trong hai tháng trong khi kho B đã chuyển sang ERP, nhưng quyết định cuối cùng vẫn là thay thế WMS cũ. Phải ghi rõ ngày dự kiến kết thúc vận hành song song và điều kiện được phép dừng.

Một hệ thống được thay thế cũng chưa chắc được xóa. Dữ liệu lịch sử có thể cần lưu trong kho lưu trữ chỉ đọc để phục vụ truy vết, kế toán, kiểm toán hoặc nghĩa vụ lưu giữ; quyền truy cập, thời hạn và cách khôi phục phải được phê duyệt riêng.

## 3. Bắt đầu bằng danh mục hệ thống hiện trạng (*as-is*)

Trước khi đưa ra quyết định, nhóm triển khai cần thống nhất **ranh giới phạm vi ERP**, liệt kê cả ứng dụng nội bộ, dịch vụ SaaS, công cụ của nhà cung cấp, bảng tính và giao tiếp thủ công có ảnh hưởng đến dữ liệu trọng yếu. Một bảng Excel xuất nhập thủ công mỗi tối có thể là tích hợp nghiệp vụ quan trọng dù chưa được gọi là một “hệ thống”.

Với mỗi ứng dụng, tối thiểu cần thu thập:

1. **Định danh và người chịu trách nhiệm:** tên, phiên bản, nhà cung cấp, phòng ban sử dụng, chủ quy trình (*business owner*) và chủ kỹ thuật.
2. **Năng lực nghiệp vụ:** quy trình đang phục vụ, khối lượng giao dịch, địa điểm áp dụng, vấn đề hiện hữu và yêu cầu bắt buộc.
3. **Dữ liệu:** đối tượng dữ liệu, nơi tạo/sửa, khóa định danh, chất lượng, dữ liệu lịch sử, phân loại nhạy cảm và yêu cầu lưu giữ.
4. **Phụ thuộc:** nguồn vào, đầu ra, hình thức trao đổi (API, file, nhập tay), tần suất, hệ thống nhận và thời điểm bắt buộc có dữ liệu.
5. **Hạ tầng và thương mại:** công nghệ, quyền truy cập, giấy phép, hợp đồng, thời hạn kết thúc hỗ trợ, phí vận hành và giới hạn tích hợp.
6. **Rủi ro chuyển đổi:** thời gian được phép gián đoạn, yêu cầu tuân thủ, kiểm soát phân nhiệm, mức độ sẵn sàng của dữ liệu và khả năng hoàn nguyên.

Một mẫu danh mục có thể dùng ngay:

| Mã | Hệ thống hiện tại | Quy trình/chức năng | Chủ nghiệp vụ | Dữ liệu cốt lõi | Kết nối hiện tại | Vấn đề hoặc ràng buộc |
|---|---|---|---|---|---|---|
| APP-01 | Phần mềm kế toán cũ | Sổ cái, công nợ, khóa sổ | Kế toán trưởng | Tài khoản, số dư, chứng từ | Nhận file bán hàng | Trùng nhập liệu với kho |
| APP-02 | WMS cũ | Nhập/xuất và tồn kho theo vị trí | Trưởng kho | SKU, lô, vị trí, tồn | Gửi tồn về kế toán | Cần kiểm soát lô và kiểm kê |
| APP-03 | CRM | Cơ hội bán hàng, chăm sóc khách | Giám đốc kinh doanh | Lead, cơ hội, liên hệ | Xuất khách hàng sang kế toán | Đội bán hàng vẫn cần chức năng chuyên sâu |

Bảng trên chỉ là dữ liệu minh họa. Trong dự án thật, mỗi dòng phải có bằng chứng từ phỏng vấn, tài liệu hệ thống hoặc quan sát nghiệp vụ, kèm tên người xác nhận. Đặc biệt, không mặc định rằng các hệ thống được liệt kê là toàn bộ phạm vi: cần phỏng vấn cả những bộ phận chỉ tiêu thụ dữ liệu ở cuối quy trình, như tài chính, kiểm soát nội bộ và chăm sóc khách hàng.

## 4. Đánh giá phương án theo quy tắc nhất quán

### 4.1. Cổng kiểm tra bắt buộc

Trước khi chấm điểm, loại bỏ các phương án không vượt qua các điều kiện bắt buộc:

- **Nghiệp vụ:** phương án có xử lý được trường hợp thực tế quan trọng, ngoại lệ và kiểm soát phê duyệt hay không? Ví dụ, nếu kho bắt buộc quản lý hạn dùng theo lô nhưng ERP dự kiến không hỗ trợ, không thể tuyên bố thay thế WMS chỉ vì ERP có chức năng “quản lý tồn kho”.
- **Pháp lý, bảo mật và lưu trữ:** dữ liệu bắt buộc phải được bảo vệ, lưu giữ hoặc phát hành qua một dịch vụ được phép hay không? Cách phân quyền và truy vết có đáp ứng yêu cầu kiểm soát không?
- **Kỹ thuật và chuyển đổi:** có thể truy xuất dữ liệu, chuyển đổi khóa mã, thiết lập giao diện và hoàn tất kiểm thử trong khung thời gian chấp nhận được không? Có phương án xử lý nếu một dịch vụ chưa sẵn sàng trước ngày chạy chính thức không?

Nếu chưa có bằng chứng đáp ứng một điều kiện bắt buộc, ghi **“chờ xác minh”** cùng chủ sở hữu và hạn chốt, thay vì gán kết luận chắc chắn.

### 4.2. So sánh các phương án còn khả thi

Sau cổng bắt buộc, so sánh theo cùng một bộ tiêu chí:

| Tiêu chí | Câu hỏi ra quyết định |
|---|---|
| Mức phù hợp nghiệp vụ | Người dùng có thực hiện đủ nghiệp vụ chính và ngoại lệ với mức kiểm soát yêu cầu không? |
| Tính đơn giản và khả năng quản trị | Phương án có giảm nhập trùng, giảm số nguồn dữ liệu và làm rõ trách nhiệm vận hành không? |
| Tổng chi phí sở hữu | Bao gồm giấy phép, triển khai, tích hợp, lưu trữ, đào tạo, hỗ trợ và chi phí thay đổi sau triển khai? |
| Rủi ro dữ liệu và tuân thủ | Chất lượng, khả năng di chuyển, tính toàn vẹn và truy vết của dữ liệu được bảo đảm đến đâu? |
| Khả thi theo thời gian | Có đủ thời gian khảo sát, cấu hình, kiểm thử, đào tạo, chạy thử chuyển đổi và xử lý lỗi? |
| Khả năng mở rộng và liên thông | Có hỗ trợ khối lượng tương lai, API/file an toàn, giám sát và xử lý sự cố? |

Có thể dùng thang điểm 1–5 (5 là tốt nhất), chấm **từng phương án** theo cùng tiêu chí, sau đó nhân trọng số đã được các bên phê duyệt. Ví dụ minh họa cho một CRM:

| Tiêu chí | Trọng số | Thay CRM bằng ERP | Giữ độc lập | Giữ và tích hợp |
|---|---:|---:|---:|---:|
| Đáp ứng nghiệp vụ | 30% | 3 | 2 | 5 |
| Khả thi trước hạn triển khai | 20% | 2 | 4 | 4 |
| Chi phí toàn vòng đời | 15% | 2 | 4 | 3 |
| Kiểm soát dữ liệu và rủi ro | 20% | 3 | 2 | 4 |
| Khả năng liên thông dài hạn | 15% | 3 | 2 | 5 |
| **Điểm có trọng số** | **100%** | **2,65/5** | **2,70/5** | **4,30/5** |

Điểm số chỉ hỗ trợ thảo luận; không thay thế thử nghiệm chức năng, đánh giá rủi ro và phê duyệt của chủ quy trình. Trọng số phải phù hợp ưu tiên của doanh nghiệp. Một phương án có điểm cao vẫn bị loại nếu không đáp ứng điều kiện bắt buộc.

### 4.3. Ai có quyền chốt quyết định?

Đề xuất nên được lập bởi nhóm phân tích nghiệp vụ cùng kiến trúc sư giải pháp, có ý kiến của người phụ trách dữ liệu, an ninh thông tin và các nhóm liên quan. **Chủ quy trình nghiệp vụ** xác nhận năng lực và kiểm soát; **kiến trúc sư/tích hợp** xác nhận khả thi kỹ thuật; **đơn vị quản trị dữ liệu** xác nhận nguồn dữ liệu chuẩn và cách đối soát; **ban điều hành dự án** phê duyệt quyết định, phạm vi, chi phí và rủi ro còn lại theo cơ chế quản trị dự án. Không giao quyền quyết định chỉ cho nhà cung cấp ERP hoặc chỉ cho bộ phận CNTT.

## 5. Ví dụ: xác định hệ thống đích cho doanh nghiệp phân phối

Giả sử một doanh nghiệp phân phối chuẩn bị triển khai ERP cho **tài chính, mua hàng, bán hàng và tồn kho**. ERP dự kiến hỗ trợ quản lý lô, vị trí kho, công nợ và các luồng phê duyệt cần thiết; khả năng này đã được xác minh bằng kịch bản thử nghiệm. Doanh nghiệp vẫn dùng CRM chuyên biệt, website đặt hàng, dịch vụ hóa đơn điện tử và nền tảng học tập nội bộ.

Ma trận phương án trạng thái đích có thể như sau:

| Hệ thống hiện hữu | Quyết định đích | Lý do chính | Hạng mục phải bàn giao |
|---|---|---|---|
| Kế toán cũ | **Thay thế bằng phân hệ tài chính ERP** | Giao dịch tài chính và công nợ được quản lý tập trung, giảm ghi nhận hai lần. | Di chuyển số dư đầu kỳ, công nợ còn mở; lưu chứng từ lịch sử chỉ đọc; đối soát sổ cái và công nợ. |
| WMS cũ | **Thay thế bằng phân hệ kho ERP** | Các nghiệp vụ nhập/xuất, lô, vị trí và kiểm kê đã được ERP chứng minh đáp ứng. | Kiểm kê tại thời điểm chuyển đổi, chuyển tồn theo SKU–kho–vị trí–lô, xử lý giao dịch đang dở dang. |
| CRM chuyên biệt | **Giữ lại và tích hợp** | Đội bán hàng cần quy trình quản lý cơ hội và tương tác chuyên sâu. | Luồng khách hàng đã phê duyệt sang ERP; trả mã khách hàng ERP và trạng thái tín dụng cần thiết về CRM. |
| Website bán hàng | **Giữ lại và tích hợp** | Website tiếp tục xử lý giỏ hàng/trải nghiệm đặt hàng, ERP thực hiện đơn hàng và tồn kho. | Gửi đơn xác nhận vào ERP; nhận mã đơn, tình trạng thực hiện, thông tin khả dụng hàng theo quy tắc thống nhất. |
| Dịch vụ hóa đơn điện tử | **Giữ lại và tích hợp** | Tiếp tục sử dụng dịch vụ phát hành chứng từ chuyên biệt đã được doanh nghiệp lựa chọn. | Gửi dữ liệu phát hành từ ERP, nhận số tham chiếu và trạng thái phát hành/hủy, đối soát chứng từ. |
| Nền tảng học tập nội bộ | **Giữ lại độc lập** | Không thuộc quy trình tài chính–chuỗi cung ứng và không cần trao đổi dữ liệu với ERP trong phạm vi dự án. | Xác nhận không có phụ thuộc ngầm; tiếp tục phân quyền, hỗ trợ và giám sát theo quy trình riêng. |

**Điều kiện quan trọng:** nếu thử nghiệm cho thấy ERP chưa hỗ trợ một nghiệp vụ kho bắt buộc, quyết định thay WMS phải được mở lại. Khi đó có thể duy trì WMS và tích hợp với ERP, hoặc đổi phạm vi/lộ trình; không được tự bỏ kiểm soát nghiệp vụ chỉ để kịp ngày triển khai.

Sơ đồ luồng ở trạng thái đích:

```mermaid
flowchart LR
    CRM[CRM: cơ hội bán hàng] -->|Khách hàng đã duyệt| ERP[ERP: tài chính, bán hàng, kho]
    ERP -->|Mã khách hàng và trạng thái cần thiết| CRM
    WEB[Website đặt hàng] -->|Đơn hàng xác nhận| ERP
    ERP -->|Trạng thái đơn và hàng khả dụng| WEB
    ERP -->|Yêu cầu phát hành hóa đơn| INV[Dịch vụ hóa đơn điện tử]
    INV -->|Tham chiếu và trạng thái phát hành| ERP
    OLD[(Kế toán và WMS cũ)] -.->|Dữ liệu chuyển đổi đã đối soát| ERP
    OLD -.-> ARCH[(Lưu trữ lịch sử chỉ đọc)]
```

Đường dữ liệu chuyển đổi từ hệ thống cũ trong sơ đồ là hoạt động **hữu hạn trước chuyển đổi**, không phải tích hợp chạy thường trực. Nền tảng học tập độc lập không có kết nối ERP nên không xuất hiện trong sơ đồ luồng.

## 6. Khi thay thế: phải quyết định dữ liệu nào đi và dữ liệu nào được lưu lại

Không nên đặt mục tiêu mặc định “chuyển toàn bộ cơ sở dữ liệu cũ sang ERP”. Đích đến phải dựa trên nhu cầu vận hành, kiểm soát, tra cứu và khả năng của mô hình dữ liệu ERP.

| Nhóm dữ liệu | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Dữ liệu chủ (*master data*) | Mã hàng, đơn vị tính, nhà cung cấp, khách hàng, tài khoản kế toán | Làm sạch, chuẩn hóa, loại trùng, ánh xạ và nhập vào hệ thống được chỉ định làm nguồn chuẩn. |
| Số dư và giao dịch mở | Tồn kho tại ngày khóa, công nợ phải thu/phải trả, đơn mua/chuyển kho chưa hoàn tất | Chốt thời điểm, chuyển vào ERP theo quy tắc có kiểm soát, đối soát tổng và chi tiết. |
| Giao dịch lịch sử đã đóng | Chứng từ đã hạch toán, phiếu kho cũ | Xem xét di chuyển một phần nếu ERP cần; phần còn lại lưu trong kho tra cứu được phê duyệt. |
| Dữ liệu cấu hình và quyền | Người dùng, vai trò, hạn mức, phê duyệt | Thiết kế quyền theo vai trò ERP và nguyên tắc phân nhiệm; tránh sao chép nguyên xi quyền không còn phù hợp. |
| Dữ liệu kỹ thuật tạm | Log, file trung gian, bảng tạm | Xác định nhu cầu truy vết/lưu giữ; không coi đây mặc nhiên là dữ liệu nghiệp vụ phải nhập ERP. |

Một kế hoạch thay thế tối thiểu phải làm rõ:

1. **Tập dữ liệu và nơi nhận:** dữ liệu gì đi từ hệ thống nào đến đối tượng nào trong ERP, ai là chủ sở hữu, các trường bắt buộc, quy tắc ánh xạ mã và quy tắc loại trùng.
2. **Mốc chốt dữ liệu:** thời điểm khóa giao dịch ở hệ thống cũ, cách xử lý giao dịch phát sinh trong khoảng gián đoạn và cơ chế ngăn nhập hai lần.
3. **Đối soát:** ai ký xác nhận, so sánh theo khóa nào, tổng tiền/tồn lượng/số bản ghi nào, mức sai lệch chấp nhận được và cách giải quyết sai lệch. Với số dư kế toán và tồn kho trọng yếu, mục tiêu thường là **khớp hoàn toàn sau khi xử lý các điều chỉnh đã duyệt**.
4. **Diễn tập:** ít nhất một lần chạy thử di chuyển trên dữ liệu đại diện, kiểm tra chất lượng, đo thời lượng và luyện xử lý lỗi trước ngày chính thức.
5. **Lưu trữ và ngừng hệ thống:** xác định dữ liệu lịch sử còn phải tra cứu, vai trò được xem, thời gian lưu, đầu mối hỗ trợ, mốc hết giấy phép và quy trình tắt các giao diện cũ.

Ví dụ, với WMS cũ, tổng tồn 1.000 đơn vị là chưa đủ để đối soát nếu ERP quản lý theo kho, vị trí, lô và hạn dùng. Phải kiểm tra đúng **1.000 đơn vị được phân bổ theo từng tổ hợp mã hàng–kho–vị trí–lô**, đồng thời xử lý các phiếu đang chờ hoàn tất. Tồn tổng khớp nhưng sai lô vẫn có thể khiến xuất hàng và truy xuất nguồn gốc thất bại.

Việc tắt hệ thống chỉ được phê duyệt sau khi nghiệm thu dữ liệu, quy trình ERP, khả năng tra cứu lịch sử và đường hỗ trợ sau chuyển đổi. Nếu cần quay lại hệ thống cũ khi chuyển đổi thất bại, kế hoạch phải xác định điểm quyết định quay lại, cách đồng bộ những giao dịch đã thực hiện trong khoảng thử chạy và ai có quyền ra lệnh.

## 7. Khi giữ lại và tích hợp: xác định ranh giới nghiệp vụ, dữ liệu và kiểm soát

Lựa chọn “tích hợp với ERP” mới là một quyết định ở mức định hướng. Muốn biến nó thành phạm vi triển khai có thể ước lượng và kiểm thử, cần mô tả **hợp đồng giao tiếp** cho từng luồng.

### 7.1. Chỉ định hệ thống có thẩm quyền trên từng đối tượng dữ liệu

Hai ứng dụng cùng lưu “khách hàng” không có nghĩa cả hai đều được tự ý sửa toàn bộ trường dữ liệu. Trong ví dụ ở mục 5, có thể thống nhất:

| Đối tượng hoặc trường | Nguồn có thẩm quyền | Quy tắc tạo/sửa và truyền dữ liệu |
|---|---|---|
| Lead, cơ hội, lịch sử tương tác | CRM | CRM tạo và quản lý; ERP không ghi đè hoạt động bán hàng. |
| Mã khách hàng chính thức, điều khoản thanh toán, hạn mức tín dụng | ERP | CRM gửi yêu cầu tạo khách hàng đã phê duyệt; ERP cấp mã và phản hồi thông tin được phép dùng. |
| Đơn hàng đã chốt để thực hiện | ERP | Website gửi yêu cầu tạo đơn có mã tham chiếu nguồn; ERP xác nhận mã đơn và quản lý thay đổi nghiệp vụ sau khi tiếp nhận. |
| Giỏ hàng và trải nghiệm thanh toán | Website | Website quản lý; chỉ truyền thông tin cần thiết khi đơn hàng được xác nhận. |
| Tồn kho có thể cam kết | ERP | ERP tính theo quy tắc đặt giữ hàng; website hiển thị dữ liệu kèm thời điểm cập nhật, tránh hứa chắc theo số liệu đã cũ. |
| Kết quả phát hành hóa đơn | Dịch vụ phát hành | Dịch vụ trả mã/số tham chiếu, trạng thái phát hành hoặc hủy; ERP ghi nhận và đối soát với giao dịch gốc. |

**Nguồn có thẩm quyền** có thể được xác định đến từng trường hoặc trạng thái, không nhất thiết cả một bảng dữ liệu đều chỉ thuộc một hệ thống. Phải có khóa đối chiếu ổn định, ví dụ `crmCustomerId` ↔ `erpCustomerId`, để tránh tạo khách hàng trùng khi giao tiếp được gửi lại.

### 7.2. Đặc tả tối thiểu cho từng giao diện

| Nội dung cần chốt | Câu hỏi phải trả lời |
|---|---|
| Sự kiện kích hoạt và chiều dữ liệu | Tạo/sửa ở đâu? ERP nhận hay gửi? Khi nào phát sinh sự kiện? |
| Dữ liệu và hợp đồng | Trường bắt buộc, phiên bản, định dạng, khóa định danh, mã lỗi và quy tắc ánh xạ nào được dùng? |
| Tần suất và độ trễ | Gần thời gian thực, theo lô hay theo lịch? Độ trễ tối đa nghiệp vụ chấp nhận được là bao nhiêu? |
| Bảo mật và phân quyền | Xác thực dịch vụ, quyền tối thiểu, mã hóa, nhật ký truy cập, dữ liệu nhạy cảm nào bị giới hạn? |
| Đảm bảo giao dịch | Nếu gửi hai lần, mất kết nối hoặc nhận sự kiện sai thứ tự thì ứng dụng xử lý thế nào? |
| Theo dõi và đối soát | Ai theo dõi hàng đợi lỗi, số bản ghi, trạng thái, giao dịch thiếu và đối soát cuối ngày? |
| Khôi phục | Có cơ chế gửi lại an toàn, tạm dừng, xử lý thủ công và người trực hỗ trợ không? |

Ví dụ giao diện `IF-ORD-01` từ website đến ERP:

```json
{
  "sourceSystem": "WEB",
  "sourceOrderId": "WEB-2026-0042",
  "eventType": "OrderConfirmed",
  "eventVersion": 3,
  "occurredAt": "2026-12-15T09:30:00+07:00",
  "currency": "VND",
  "lines": [
    { "sku": "SP-100", "quantity": 2, "unitPrice": 125000 }
  ]
}
```

Đây là ví dụ mô tả, chưa phải API chuẩn của một nhà cung cấp. Hợp đồng thực tế còn cần định nghĩa xác thực, mã khách hàng, địa chỉ giao hàng, thuế, trạng thái thanh toán, validation và quy tắc lỗi tương ứng. ERP có thể dùng tổ hợp `sourceSystem + sourceOrderId + eventVersion` để kiểm tra thông điệp gửi lặp; quy tắc phiên bản phải được hai bên xác nhận. Nếu thông điệp được gửi lại, ERP phải trả về kết quả đã tạo hoặc cập nhật an toàn thay vì sinh thêm đơn mới.

Không cần ép mọi luồng thành đồng bộ tức thì. Danh mục sản phẩm có thể chuyển theo lịch nếu nghiệp vụ cho phép; xác nhận đơn hàng và giữ tồn kho thường đòi hỏi cơ chế phản hồi nhanh hơn. Chọn API, sự kiện hoặc file theo yêu cầu độ trễ, khả năng hệ thống và cơ chế phục hồi, thay vì chọn chỉ vì đó là công nghệ mới.

### 7.3. Kiểm thử tích hợp là kiểm thử quy trình liên phòng ban

Kiểm thử thành công một API trả mã `200` chưa chứng minh quy trình bán hàng hoạt động. Cần kiểm thử chuỗi **khách hàng được duyệt → đặt hàng → kiểm tra tồn/hạn mức → xác nhận đơn → xuất kho → ghi nhận công nợ → phát hành hóa đơn → đối soát** với cả đường thành công và ngoại lệ.

Các trường hợp cần có trong kịch bản gồm đơn bị gửi lặp, khách hàng chưa được cấp mã, hết tồn trong khi website hiển thị hàng khả dụng, mất kết nối dịch vụ phát hành, trả kết quả trễ, thay đổi số lượng đơn, hủy đơn và giao dịch phát sinh gần thời điểm khóa dữ liệu. Mỗi kịch bản phải xác nhận **kết quả nghiệp vụ và dữ liệu ở cả hai đầu**, quyền của người thực hiện, dấu vết kiểm tra và cơ chế xử lý lỗi.

## 8. Chuyển quyết định kiến trúc thành kế hoạch triển khai

Sau khi thống nhất danh mục, nhóm dự án tạo một **sổ quyết định hệ thống** (*system disposition register*). Mỗi bản ghi cần đủ thông tin để người khác kiểm tra lý do và tác động của quyết định, ví dụ:

| Trường | Giá trị minh họa |
|---|---|
| Mã quyết định | DEC-CRM-01 |
| Ứng dụng / phạm vi | CRM, quản lý cơ hội và khách hàng tiềm năng |
| Phương án đích | Giữ lại và tích hợp với ERP |
| Lý do và bằng chứng | CRM cần cho hoạt động bán hàng; thử nghiệm chứng minh kết nối tạo khách hàng đáp ứng yêu cầu |
| Chủ quy trình | Giám đốc kinh doanh |
| Chủ dữ liệu / tích hợp | Quản trị dữ liệu khách hàng / trưởng nhóm tích hợp |
| Hệ thống nguồn chuẩn | Lead và cơ hội: CRM; mã khách hàng và tín dụng: ERP |
| Phụ thuộc | IF-CUS-01; phân quyền đọc tình trạng tín dụng; ánh xạ mã khách hàng |
| Rủi ro / điều kiện | Trùng khách hàng khi gửi lại; cần cơ chế chống trùng và đối soát |
| Giai đoạn và trạng thái | Dự kiến go-live đợt 1; chờ phê duyệt sau kiểm thử đầu cuối |
| Người phê duyệt / thời điểm | Điền sau khi hội đồng dự án chốt |

Ngoài sổ quyết định, cần có danh mục giao diện, danh mục đối tượng di chuyển dữ liệu, sơ đồ nghiệp vụ và ranh giới dữ liệu, ma trận phân quyền, bản đồ phụ thuộc chuyển đổi và danh sách hệ thống sẽ đóng/lưu trữ. Những đầu ra này phải được đưa vào kế hoạch với **người phụ trách, công việc, mốc kiểm thử và tiêu chí hoàn thành**; nếu không, quyết định ở hội thảo rất dễ bị quên trong quá trình cấu hình ERP.

### 8.1. Quy trình làm việc đề xuất

1. **Chốt mục tiêu triển khai:** ERP sẽ chuẩn hóa quy trình nào, giảm vấn đề gì, đơn vị và đợt triển khai nào nằm trong phạm vi?
2. **Lập danh mục hiện trạng và phụ thuộc:** kiểm tra cả luồng tự động lẫn chuyển file/nhập tay, xác nhận với từng chủ quy trình.
3. **Thiết kế năng lực và luồng dữ liệu đích:** ứng dụng nào xử lý từng bước nghiệp vụ; dữ liệu được tạo, duyệt, đồng bộ ở đâu?
4. **Đánh giá ba phương án và các điều kiện bắt buộc:** tổ chức trình diễn hoặc thử nghiệm với những điểm chưa chắc chắn.
5. **Phê duyệt ma trận quyết định:** lưu lý do, bằng chứng, điều kiện và người chịu trách nhiệm, quản lý thay đổi nếu quyết định được mở lại.
6. **Phân rã thành hạng mục triển khai:** fit–gap, cấu hình, dữ liệu, giao diện, phân quyền, kiểm thử, đào tạo, chuyển đổi, lưu trữ và ngừng hệ thống.
7. **Nghiệm thu theo từng giai đoạn:** đánh giá điều kiện sẵn sàng go-live và điều kiện đóng hệ thống cũ sau ổn định vận hành.

Không nhất thiết toàn bộ hệ thống phải chuyển cùng một ngày. Chẳng hạn, doanh nghiệp có thể thay phần mềm kế toán ở đợt 1 và thay WMS ở đợt 2, nhưng phải nêu rõ **giao diện tạm thời giữa WMS cũ và ERP** trong khoảng chuyển tiếp: chiều dữ liệu, cách đối soát, chủ sở hữu và ngày tháo bỏ. Nếu không ghi nhận đây là phụ thuộc chuyển đổi, thiết kế đích dù đúng vẫn có thể thất bại tại đợt triển khai đầu tiên.

### 8.2. Tiêu chí chấp nhận quyết định và trạng thái sẵn sàng chuyển đổi

Một tập tiêu chí để dự án điều chỉnh và phê duyệt có thể gồm:

- **Phạm vi:** mọi ứng dụng có ảnh hưởng đến các quy trình ERP trong phạm vi đều có chủ sở hữu và phương án đích được phê duyệt hoặc ngoại lệ đang được theo dõi rõ ràng.
- **Tích hợp:** mỗi giao diện có mô tả dữ liệu, chiều trao đổi, độ trễ, mã định danh, quy tắc lỗi, trách nhiệm giám sát và kịch bản kiểm thử đầu cuối.
- **Di chuyển dữ liệu:** từng đối tượng cần chuyển có quy tắc ánh xạ, thử nghiệm và biên bản đối soát với ngưỡng được duyệt; sai lệch trọng yếu đã được xử lý.
- **Bảo mật và kiểm soát:** quyền theo vai trò, phân nhiệm, tài khoản dịch vụ và quyền đọc dữ liệu lưu trữ đã được kiểm thử.
- **Vận hành:** có người tiếp nhận sự cố, hướng xử lý giao diện lỗi, thời điểm khóa dữ liệu, kế hoạch hỗ trợ sau go-live và điều kiện dừng hệ thống cũ.
- **Kiểm thử nghiệp vụ:** chủ quy trình ký nhận các kịch bản liên phòng ban chính, kể cả trường hợp ngoại lệ và cơ chế xử lý giao dịch bị gián đoạn.

Các tiêu chí trên là điểm khởi đầu. Ngưỡng định lượng như số lỗi nghiêm trọng còn tồn, mức chênh lệch đối soát, thời gian đáp ứng hoặc thời gian gián đoạn phải được **chốt theo rủi ro thực tế của dự án**, không tự coi một con số chung là chuẩn cho mọi ERP.

## 9. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Vì sao gây hại | Cách phòng tránh |
|---|---|---|
| Thấy ERP có cùng tên phân hệ là lập tức thay hệ thống cũ | Bỏ sót ngoại lệ, báo cáo, quy tắc và kiểm soát chuyên sâu. | Thử các kịch bản nghiệp vụ quan trọng trước khi chốt. |
| Chỉ xét hệ thống chính, bỏ qua file và ứng dụng vệ tinh | Chặn luồng dữ liệu, tạo điểm nhập thủ công không ai sở hữu. | Lập bản đồ phụ thuộc đầu vào–đầu ra cho cả luồng thủ công. |
| “Giữ lại” nhưng không quyết định có tích hợp không | Hai bên sử dụng dữ liệu khác nhau, người dùng phải cập nhật trùng. | Xác định rõ giữ độc lập hay giữ và tích hợp theo từng luồng. |
| Cả CRM và ERP đều được sửa mã, địa chỉ hoặc điều khoản khách hàng tùy ý | Bản ghi xung đột, phát sinh khách hàng trùng và lệch công nợ. | Chọn nguồn dữ liệu chuẩn theo đối tượng/trường, định nghĩa đồng bộ và cơ chế chống trùng. |
| Gọi toàn bộ dữ liệu lịch sử là dữ liệu phải di chuyển | Tăng thời gian, chi phí và rủi ro mà không tăng giá trị vận hành. | Phân tách dữ liệu chủ, giao dịch mở, lịch sử cần tra cứu và dữ liệu kỹ thuật. |
| Không quản lý tích hợp tạm trong thời kỳ chuyển đổi theo đợt | Hệ thống cũ và ERP mất đồng bộ, khó ngừng ứng dụng cũ. | Ghi rõ giao diện tạm, hạn sử dụng, tiêu chí loại bỏ và người phụ trách. |
| Chốt phương án khi chưa có chủ nghiệp vụ và dữ liệu ký nhận | Ranh giới trách nhiệm mơ hồ, UAT và đối soát thiếu người chịu trách nhiệm. | Dùng sổ quyết định, có phê duyệt và theo dõi điều kiện còn mở. |

## 10. Bài tập tình huống tự kiểm tra

Một doanh nghiệp bán buôn dự kiến go-live ERP cho tài chính, mua hàng và quản lý kho sau sáu tháng. Nhóm khảo sát ghi nhận:

- Phần mềm kế toán A quản lý sổ cái và công nợ; ERP đã đạt thử nghiệm các nghiệp vụ cần thiết. Dữ liệu còn 18 tháng chứng từ phải tra cứu theo chính sách lưu giữ của doanh nghiệp.
- WMS B quản lý lô và hạn dùng. ERP chưa vượt qua thử nghiệm cảnh báo hạn dùng trong một tình huống xuất kho bắt buộc.
- CRM C quản lý cơ hội và khách hàng; trưởng kinh doanh xác nhận phải giữ các tính năng chuyên sâu. Kế toán cần khách hàng đã duyệt và hạn mức tín dụng thống nhất.
- Ứng dụng D quản lý tài liệu đào tạo nội bộ, hiện không trao đổi dữ liệu và không phụ thuộc quy trình ERP.

**Yêu cầu:** với từng hệ thống, đề xuất phương án đích hoặc trạng thái chờ quyết định; nêu một rủi ro lớn nhất, một đầu ra cần làm để có thể triển khai và một bằng chứng chấp nhận trước go-live. Đặc biệt, hãy phân biệt quyết định trạng thái đích với giải pháp vận hành tạm thời khi ERP chưa sẵn sàng thay thế WMS.

<details>
<summary>Gợi ý tự đối chiếu</summary>

| Hệ thống | Hướng xử lý phù hợp với dữ kiện | Kiểm soát cần có |
|---|---|---|
| A | Thay bằng ERP; giữ dữ liệu lịch sử tra cứu theo chính sách được phê duyệt. | Đối soát số dư và công nợ, kiểm tra truy xuất chứng từ lưu trữ. |
| B | **Chưa đủ căn cứ để quyết định thay thế.** Mở vấn đề fit–gap, kiểm tra phương án bổ sung chức năng hoặc giữ WMS và tích hợp tạm/đích. | Kịch bản xuất theo hạn dùng phải đạt; nếu duy trì B thì phải có hợp đồng giao tiếp, đối soát tồn và lộ trình rõ ràng. |
| C | Giữ lại và tích hợp. | ERP/CRM thống nhất mã khách hàng, nguồn chuẩn và phép cập nhật; kiểm thử tạo khách hàng, trả mã và xử lý trùng. |
| D | Giữ lại độc lập nếu xác nhận thực sự không có phụ thuộc ngầm. | Chủ ứng dụng ký xác nhận ranh giới và tiếp tục chịu trách nhiệm vận hành. |

Không có phương án đúng tuyệt đối nếu điều kiện đầu vào thay đổi. Phương án được chấp nhận khi nêu rõ giả định, bằng chứng, trách nhiệm và tác động đến phạm vi triển khai.

</details>

## 11. Checklist đầu ra của bước xác định hệ thống

Trước khi kết thúc công việc này, người phụ trách triển khai nên trả lời được các câu hỏi:

- [ ] Đã xác định đầy đủ hệ thống, bảng tính, dịch vụ bên ngoài và luồng dữ liệu ảnh hưởng đến ERP trong phạm vi chưa?
- [ ] Từng hệ thống đã có **một phương án trạng thái đích**, lý do, người duyệt và điều kiện còn mở chưa?
- [ ] Các trường hợp vừa giữ lại vừa tích hợp đã có danh mục giao diện và trách nhiệm xử lý lỗi chưa?
- [ ] Từng đối tượng dữ liệu chủ/giao dịch đã có nguồn chuẩn, khóa đối chiếu và quy tắc sửa đổi chưa?
- [ ] Các hệ thống thay thế đã có kế hoạch dữ liệu mở, lưu trữ lịch sử, đối soát, phân quyền và ngừng vận hành chưa?
- [ ] Các phụ thuộc trong giai đoạn vận hành song song đã có hạn kết thúc và kế hoạch tháo bỏ chưa?
- [ ] Kịch bản kiểm thử liên phòng ban, tiêu chí nghiệm thu và phương án hỗ trợ sau go-live đã phản ánh đầy đủ các quyết định trên chưa?

**Kết quả cần đạt:** một ma trận hệ thống đích được xác nhận và có thể truy vết từ mục tiêu triển khai ERP đến từng quyết định thay thế, giữ lại hoặc tích hợp; từ mỗi quyết định phải lần ra được công việc dữ liệu, giao diện, phân quyền, kiểm thử, chuyển đổi và người chịu trách nhiệm. Đây là cơ sở để quản trị phạm vi và nghiệm thu ERP mà không bỏ sót hệ thống liên quan.
