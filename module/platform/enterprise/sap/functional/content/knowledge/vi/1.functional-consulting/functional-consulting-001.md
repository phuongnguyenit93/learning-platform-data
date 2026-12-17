# Phạm vi công việc functional từ yêu cầu nghiệp vụ đến cấu hình, kiểm thử và vận hành

## 1. Functional chịu trách nhiệm về điều gì?

Trong SAP, functional consultant chuyển nhu cầu vận hành của doanh nghiệp thành một quy trình có thể thực hiện, kiểm soát và kiểm chứng trên hệ thống. Công việc bắt đầu từ việc hiểu mục tiêu nghiệp vụ, tiếp tục qua thiết kế và cấu hình, rồi kéo dài đến kiểm thử, chuyển đổi dữ liệu, đưa vào sử dụng và xử lý vấn đề trong vận hành.

Kết quả cần đạt là một chuỗi nghiệp vụ hoạt động đúng với dữ liệu thật, có bằng chứng đối chiếu và người chịu trách nhiệm rõ ràng. Biết vị trí một tham số cấu hình hoặc chạy thành công một giao dịch chỉ là một phần của năng lực này.

Trong phạm vi **SAP_FUNCTIONAL**, người học cần nhìn đồng thời các nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Ví dụ, một lần nhận hàng mua có thể đồng thời thay đổi tồn kho và tạo bút toán kế toán; một lần xuất hàng bán có thể ảnh hưởng số lượng hàng, giá vốn và trạng thái giao hàng. Vì vậy, functional phải giải thích được cả thao tác tại phân hệ của mình lẫn tác động đến các phân hệ liên quan.

Sau bài này, người học có thể:

- Xác định đầu vào, công việc và sản phẩm bàn giao của từng chặng triển khai.
- Chuyển một phát biểu chung của người dùng thành yêu cầu có thể kiểm thử.
- Phân biệt thay đổi quy trình, cấu hình, dữ liệu chủ và phát triển bổ sung.
- Thiết kế kiểm thử xuyên phân hệ và đọc bằng chứng từ chứng từ đến bút toán.
- Phân loại một sự cố vận hành để giao đúng nhóm xử lý và xác minh kết quả sửa.

## 2. Giữ góc nhìn xuyên quy trình

Các tên phân hệ thường dùng giúp phân chia chuyên môn: FI cho kế toán tài chính, CO cho kiểm soát chi phí, MM cho quản lý vật tư và mua hàng, SD cho bán hàng và phân phối, PP cho hoạch định và thực hiện sản xuất. Logistics còn bao gồm các nghiệp vụ kho và vận chuyển tùy phạm vi giải pháp. Đây là cách định hướng trách nhiệm, không phải ranh giới đóng kín của quy trình.

| Chuỗi nghiệp vụ | Câu hỏi functional cần trả lời | Điểm phải đối chiếu |
|---|---|---|
| Mua hàng đến thanh toán | Mua cho tồn kho hay tiêu dùng? Khi nào nhận hàng, ghi nhận công nợ và thanh toán? | Đơn mua, nhận hàng, hóa đơn nhà cung cấp, công nợ và thanh toán |
| Bán hàng đến thu tiền | Khi nào xác nhận giao hàng? Giá và điều kiện thanh toán lấy từ đâu? | Đơn bán, giao hàng, xuất hàng, hóa đơn bán, công nợ và thu tiền |
| Sản xuất đến ghi nhận chi phí | Nhu cầu tạo ra kế hoạch nào? Nguyên liệu và hoạt động được ghi nhận ra sao? | Lệnh sản xuất, xuất nguyên liệu, xác nhận, nhập thành phẩm và chi phí |
| Ghi nhận đến lập báo cáo | Bút toán thuộc đơn vị, kỳ và đối tượng quản trị nào? | Chứng từ nguồn, sổ cái, đối tượng chi phí và báo cáo |

Không phải mọi bước đều sinh bút toán kế toán. Chẳng hạn, trong tình huống mua hàng tồn kho thông thường, việc tạo đơn mua thể hiện cam kết mua, còn bút toán tồn kho được ghi nhận tại bước nhận hàng. Khi kiểm thử, cần xác định đúng sự kiện phát sinh giá trị thay vì đòi hỏi chứng từ kế toán ở mọi bước.

Phạm vi chi tiết còn phụ thuộc sản phẩm, phiên bản và mô hình triển khai. Bài này mô tả trách nhiệm nghiệp vụ chung; tên ứng dụng, cách cấu hình và cơ chế chuyển thay đổi phải được xác định theo hệ thống của dự án.

## 3. Chuỗi công việc và sản phẩm bàn giao

Có thể tổ chức công việc theo chuỗi dưới đây. Một phát hiện mới khi kiểm thử có thể buộc nhóm quay lại làm rõ yêu cầu hoặc sửa thiết kế; đây là vòng phản hồi có quản lý.

```mermaid
flowchart LR
    A[Yêu cầu và phạm vi] --> B[Thiết kế quy trình]
    B --> C[Cấu hình và dữ liệu]
    C --> D[Kiểm thử xuyên quy trình]
    D --> E[Chuẩn bị vận hành]
    E --> F[Vận hành và cải tiến]
    D -->|Sai lệch so với yêu cầu| B
    F -->|Yêu cầu thay đổi được duyệt| A
```

| Chặng | Đầu vào chính | Functional thực hiện | Bằng chứng bàn giao |
|---|---|---|---|
| Khảo sát yêu cầu | Mục tiêu, vấn đề, giao dịch mẫu, chính sách | Hỏi, quan sát, phân tích và xác định phạm vi | Yêu cầu, sơ đồ quy trình, tiêu chí chấp nhận, danh sách quyết định |
| Thiết kế giải pháp | Yêu cầu và khả năng của hệ thống | Đối chiếu quy trình chuẩn, thiết kế luồng, phân loại khoảng cách | Thiết kế nghiệp vụ, phương án xử lý khoảng cách và quyết định phê duyệt |
| Cấu hình và chuẩn bị dữ liệu | Thiết kế đã thống nhất | Cấu hình trong môi trường phù hợp, phối hợp chuẩn bị dữ liệu chủ | Hồ sơ cấu hình, bộ dữ liệu mẫu, bằng chứng kiểm tra ban đầu |
| Kiểm thử | Yêu cầu, hệ thống đã cấu hình, dữ liệu | Kiểm thử chức năng và tích hợp, hỗ trợ người dùng nghiệm thu | Kịch bản, kết quả, lỗi và kết quả kiểm tra lại |
| Chuyển sang vận hành | Giải pháp đủ điều kiện, kế hoạch chuyển đổi | Đào tạo, kiểm tra dữ liệu chuyển đổi, hỗ trợ diễn tập và đối chiếu | Hướng dẫn, kết quả diễn tập, đối chiếu và xác nhận sẵn sàng |
| Vận hành | Hệ thống đang sử dụng và phản hồi thực tế | Phân tích sự cố, hỗ trợ nghiệp vụ, cải tiến được duyệt | Hồ sơ xử lý, nguyên nhân, giải pháp, bằng chứng xác minh |

Trong tài liệu triển khai SAP S/4HANA Cloud Public Edition, SAP mô tả việc đối chiếu nghiệp vụ với quy trình chuẩn trong giai đoạn Explore, sau đó triển khai cấu hình và kiểm thử trong Realize. Người học có thể dùng cách tổ chức này để hiểu quan hệ giữa yêu cầu và xây dựng giải pháp; không mặc định công cụ của Public Edition áp dụng giống hệt cho mọi hệ thống. [SAP Learning — Fit-to-Standard Analysis](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/providing-an-overview-of-the-fit-to-standard-analysis-process_aa2f7030-617a-4679-997f-c937f8a8cc03).

## 4. Từ lời nói của người dùng đến yêu cầu có thể kiểm thử

### 4.1. Làm rõ vấn đề trước khi chọn cách cấu hình

Người dùng có thể nói: “Hệ thống phải không cho trả tiền khi chưa đủ hàng.” Phát biểu này chưa đủ để triển khai. Functional cần làm rõ:

1. “Đủ hàng” so với số lượng nào: đơn mua, lần giao hay hóa đơn?
2. Có chấp nhận giao nhiều lần và thanh toán phần đã nhận hay không?
3. Hàng đã nhận nhưng đang chờ kiểm tra chất lượng có được thanh toán không?
4. Chênh lệch giá được xử lý riêng với chênh lệch số lượng như thế nào?
5. Cần ngăn ghi nhận hóa đơn, chặn thanh toán, hay chuyển sang bước phê duyệt?
6. Ai được giải phóng chặn, với căn cứ gì và có cần lưu dấu vết không?
7. Trường hợp hủy nhận hàng hoặc trả hàng sau khi đã ghi nhận hóa đơn được xử lý thế nào?

Các câu trả lời có thể dẫn đến những thiết kế khác nhau. Nếu hỏi thiếu, nhóm có thể cấu hình đúng một tham số nhưng vẫn làm sai ý định kiểm soát của doanh nghiệp.

### 4.2. Mẫu ghi nhận yêu cầu

Một yêu cầu nên có mã để nối với thiết kế và kiểm thử. Ví dụ dưới đây là quy tắc học tập của một doanh nghiệp giả định, không khẳng định một cơ chế SAP cụ thể tự động đáp ứng toàn bộ quy tắc.

| Thành phần | Ví dụ REQ-P2P-01 |
|---|---|
| Mục tiêu | Tránh thanh toán phần số lượng chưa được xác nhận nhận hàng |
| Phạm vi | Mua nguyên vật liệu nhập kho cho đơn vị A |
| Tác nhân | Nhân viên mua hàng, thủ kho, kế toán công nợ, người giải phóng chặn |
| Tiền điều kiện | Đơn mua hợp lệ; nhận hàng được ghi nhận và chưa bị đảo |
| Quy tắc | Đối chiếu hóa đơn với dữ liệu mua và nhận hàng; phần vượt điều kiện phải được xử lý theo quy trình kiểm soát đã duyệt |
| Ngoại lệ | Giao nhiều lần, hủy nhận hàng, trả hàng, chênh lệch giá; từng ngoại lệ cần quy tắc cụ thể |
| Tiêu chí chấp nhận | Ca hóa đơn khớp đi qua luồng thường; ca vượt số lượng nhận không được thanh toán tự do; hành động giải phóng có người có thẩm quyền và dấu vết |
| Chủ sở hữu quyết định | Người phụ trách quy trình mua hàng và kế toán công nợ |

Cần phân biệt **yêu cầu**, **giả định** và **quyết định**. “Nhà cung cấp luôn gửi hóa đơn sau nhận hàng” có thể mới là giả định. Nếu chưa xác nhận mà dùng nó để bỏ qua ca hóa đơn đến trước, bộ kiểm thử sẽ thiếu một nhánh quan trọng.

### 4.3. Xác định phạm vi và ưu tiên

Một yêu cầu cần nêu đối tượng áp dụng, đơn vị tổ chức, thời điểm, loại giao dịch và ngoại lệ. “Quản lý mua hàng” quá rộng; “kiểm soát hóa đơn của đơn mua nguyên vật liệu nhập kho tại đơn vị A, gồm nhận từng phần và trả hàng” đã đủ rõ hơn để phân tích.

Ưu tiên cần dựa trên ảnh hưởng nghiệp vụ và quan hệ phụ thuộc. Một mẫu biểu ít người dùng có thể chờ; quy tắc xác định tài khoản sai có thể ảnh hưởng toàn bộ chuỗi ghi nhận và cần được giải quyết trước khi kiểm thử tích hợp.

## 5. Thiết kế giải pháp: phân biệt đúng loại thay đổi

Functional thường phải quyết định một nhu cầu được xử lý ở đâu.

| Loại xử lý | Khi phù hợp | Ví dụ | Sản phẩm cần có |
|---|---|---|---|
| Điều chỉnh quy trình | Khác biệt xuất phát từ cách làm, có thể dùng quy trình chuẩn | Thống nhất thời điểm xác nhận nhận hàng trước khi kế toán đối chiếu hóa đơn | Quy trình, vai trò, điểm kiểm soát và hướng dẫn |
| Cấu hình | Hệ thống cung cấp lựa chọn thiết lập cho quy tắc cần dùng | Điều kiện dung sai, cấu trúc tổ chức hoặc quy tắc xác định tài khoản trong phạm vi được hỗ trợ | Giá trị cấu hình, lý do chọn, phạm vi tác động và kiểm thử |
| Dữ liệu chủ | Hành vi phụ thuộc thuộc tính của đối tượng nghiệp vụ | Thuộc tính vật tư, nhà cung cấp, khách hàng, trung tâm chi phí | Quy tắc dữ liệu, chủ sở hữu và kết quả kiểm tra chất lượng |
| Phân quyền | Người dùng thiếu hoặc có thừa quyền thực hiện chức năng | Người nhận hàng không được tự thực hiện bước phê duyệt thuộc vai trò khác | Yêu cầu quyền, kết quả kiểm thử quyền và phê duyệt phù hợp |
| Phát triển hoặc tích hợp | Cần chức năng hay trao đổi dữ liệu vượt khả năng đã xác nhận của giải pháp chuẩn | Kết nối với hệ thống bên ngoài và kiểm soát thông điệp nghiệp vụ | Đặc tả chức năng, quy tắc lỗi, dữ liệu vào/ra và tiêu chí kiểm thử |

Một lỗi gán thuộc tính vật tư không nên được xử lý ngay bằng thay đổi quy tắc toàn hệ thống. Ngược lại, sửa từng bản ghi không giải quyết được một thiết kế xác định tài khoản sai cho cả nhóm nghiệp vụ. Functional cần tách nguyên nhân để chọn đúng phạm vi thay đổi.

Khi có khoảng cách với quy trình chuẩn, cần mô tả rõ: nhu cầu nào chưa được đáp ứng, tác động nếu giữ nguyên, các phương án, chi phí vận hành và rủi ro của từng phương án. Chủ quy trình quyết định có chấp nhận thay đổi cách làm hay không; nhóm kỹ thuật đánh giá tính khả thi kỹ thuật; functional kết nối hai phía và giữ nhất quán nghiệp vụ.

### Đặc tả chức năng cho một yêu cầu phát triển

Một đặc tả hữu ích phải đủ để nhóm phát triển và nhóm kiểm thử hiểu cùng một hành vi:

- Sự kiện kích hoạt và tác nhân thực hiện.
- Đầu vào, nguồn dữ liệu, trường bắt buộc và quy tắc kiểm tra.
- Xử lý nghiệp vụ, làm tròn, đơn vị tính, ngày và tiền tệ nếu có.
- Đầu ra và chứng từ hoặc trạng thái cần hình thành.
- Trường hợp lỗi, thông điệp, cách xử lý lại và trách nhiệm vận hành.
- Ngăn xử lý trùng khi cùng một yêu cầu được gửi lại.
- Quyền truy cập và tiêu chí chấp nhận.

“Làm giống file Excel hiện tại” không đủ nếu file chứa công thức ngầm, dữ liệu thiếu hoặc cách xử lý ngoại lệ chưa được giải thích.

## 6. Cấu hình đi kèm giải thích và quản lý thay đổi

Cấu hình chuyển thiết kế thành các quy tắc hệ thống. Trước khi sửa một giá trị, functional cần biết mục tiêu nghiệp vụ, đơn vị áp dụng, dữ liệu phụ thuộc và những quy trình có thể bị ảnh hưởng.

Một hồ sơ cấu hình nên trả lời được:

| Nội dung | Điều cần ghi |
|---|---|
| Liên kết yêu cầu | Mã yêu cầu và quyết định thiết kế liên quan |
| Đối tượng và phạm vi | Thiết lập nào, áp dụng ở cấp nào, ảnh hưởng đơn vị nào |
| Giá trị thay đổi | Trạng thái trước và sau, kèm ý nghĩa nghiệp vụ |
| Lý do | Quy tắc được đáp ứng và phương án đã chọn |
| Phụ thuộc | Dữ liệu chủ, tài khoản, cấu trúc tổ chức hoặc cấu hình khác cần sẵn có |
| Kiểm chứng | Ca kiểm thử, kết quả và chứng từ bằng chứng |
| Chuyển thay đổi | Cơ chế chuyển được dự án sử dụng, trình tự và người thực hiện |

Thông thường dự án tách môi trường để xây dựng, kiểm thử và vận hành; kiến trúc cụ thể phụ thuộc mô hình triển khai. Functional thực hiện thay đổi qua cơ chế quản lý đã được thiết lập, xác minh lại sau khi chuyển và phối hợp đánh giá phương án khôi phục khi cần. Một thay đổi hoạt động trong môi trường xây dựng chưa chứng minh rằng dữ liệu, quyền và phụ thuộc ở môi trường đích đều đã đúng.

Không phải mọi thuộc tính nằm trên màn hình đều là cấu hình. Dữ liệu chủ mô tả đối tượng dùng lặp lại, như vật tư hay đối tác; dữ liệu giao dịch ghi nhận sự kiện cụ thể, như đơn mua hay hóa đơn. Việc xác định đúng loại dữ liệu giúp chọn đúng chủ sở hữu và cách sửa.

## 7. Kiểm thử: chứng minh hành vi và tác động

### 7.1. Các lớp kiểm thử có mục tiêu khác nhau

| Lớp kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Kiểm thử chức năng | Xác minh một quy tắc hoặc chức năng trong điều kiện xác định | Quy tắc đối chiếu hóa đơn xử lý đúng một ca vượt dung sai |
| Kiểm thử tích hợp | Xác minh chuỗi nghiệp vụ và dữ liệu qua nhiều phân hệ hoặc hệ thống | Mua, nhận hàng, ghi nhận hóa đơn và đối chiếu bút toán |
| Kiểm thử chấp nhận người dùng, UAT | Người dùng nghiệp vụ xác nhận giải pháp đáp ứng công việc thực tế | Kế toán và thủ kho hoàn thành các tình huống đã thống nhất |
| Kiểm thử hồi quy | Xác minh thay đổi mới không làm hỏng hành vi đang dùng | Sau khi sửa quy tắc cho nhóm vật tư A, kiểm lại nhóm B dùng chung thành phần liên quan |

Functional có thể chuẩn bị và hỗ trợ UAT, nhưng việc nghiệm thu cần người có trách nhiệm nghiệp vụ. SAP cũng mô tả UAT do chuyên gia nghiệp vụ phía khách hàng thực hiện để đối chiếu giải pháp với yêu cầu ban đầu. [SAP Learning — Test Strategy](https://learning.sap.com/courses/exploring-core-sap-cloud-implementation-tasks/explaining-the-test-strategy_fb9683e8-ed78-4fbe-adf3-7499715e7061).

### 7.2. Một ca kiểm thử cần gì?

Ca kiểm thử cần có mã yêu cầu, mục tiêu, tiền điều kiện, dữ liệu, vai trò thực hiện, bước thao tác, kết quả mong đợi và chỗ lưu bằng chứng. Kết quả mong đợi phải được viết trước khi chạy; nếu chỉ sao chép điều hệ thống vừa làm, ca kiểm thử không còn là phép đối chiếu độc lập.

Bên cạnh luồng thành công, cần chọn các nhánh có ý nghĩa:

- Dữ liệu thiếu hoặc sai đơn vị tính.
- Nhận hoặc giao hàng từng phần.
- Chênh lệch giá và số lượng ở các mức liên quan tới quy tắc.
- Hủy, trả hàng hoặc đảo chứng từ.
- Người dùng thiếu quyền hoặc không được phép phê duyệt.
- Kỳ ghi nhận không phù hợp, khi tình huống nằm trong phạm vi kiểm thử.
- Thông điệp tích hợp lỗi hoặc được gửi lại.

Không cần tạo mọi tổ hợp có thể tưởng tượng. Chọn theo rủi ro, điều kiện nghiệp vụ và vùng ảnh hưởng của thay đổi; ghi rõ phần đã và chưa được bao phủ.

### 7.3. Truy vết từ yêu cầu đến bằng chứng

Một bảng liên kết đơn giản giúp phát hiện khoảng trống:

| Yêu cầu | Thiết kế hoặc thay đổi | Kiểm thử | Bằng chứng cần giữ |
|---|---|---|---|
| REQ-P2P-01: kiểm soát thanh toán theo điều kiện đã duyệt | Quy tắc đối chiếu và luồng xử lý ngoại lệ | TC-P2P-01 khớp; TC-P2P-02 vượt số lượng; TC-P2P-03 giải phóng chặn | Chứng từ nguồn, trạng thái chặn và dấu vết người xử lý |
| REQ-INV-01: ghi nhận đúng tồn kho và bút toán | Thiết kế định giá và xác định tài khoản phù hợp | TC-INV-01 nhận hàng; TC-INV-02 đảo nhận hàng | Số lượng, giá trị tồn và chứng từ kế toán liên quan |

Yêu cầu thiếu ca kiểm thử là vùng chưa được chứng minh. Ca kiểm thử không gắn với yêu cầu hoặc rủi ro nào cần được xem lại mục đích.

## 8. Ví dụ xuyên suốt: mua nguyên vật liệu nhập kho

### 8.1. Dữ kiện và giả định học tập

Doanh nghiệp giả định mua 100 kg nguyên liệu M với đơn giá 50.000 VND/kg. Nhận đủ hàng một lần, sau đó nhận hóa đơn đúng số lượng và đơn giá. Tiền tệ chứng từ và tiền tệ ghi nhận đều là VND. Bỏ qua thuế, chi phí phụ, chênh lệch tỷ giá và chiết khấu. Giả định đây là nhận hàng có định giá vào tồn kho, giá trị nhận hàng bằng giá trị đơn mua, hóa đơn không tạo chênh lệch giá.

Các tên tài khoản dưới đây mô tả vai trò kinh tế, không phải mã tài khoản bắt buộc của một hệ thống SAP. Cách ghi nhận thực tế cần được đối chiếu với cấu hình và dữ liệu của hệ thống đang dùng.

```text
Giá trị đơn mua = 100 kg × 50.000 VND/kg = 5.000.000 VND
Giá trị nhận hàng = 5.000.000 VND
Giá trị hóa đơn = 5.000.000 VND
```

### 8.2. Functional theo dõi điều gì ở từng bước?

| Bước | Kiểm tra nghiệp vụ | Kỳ vọng theo giả định |
|---|---|---|
| Tạo đơn mua | Đối tác, vật tư, đơn vị tính, số lượng, giá, đơn vị tổ chức | Đơn mua có 100 kg, tổng 5.000.000 VND; chưa ghi tăng tồn kho |
| Nhận hàng | Tham chiếu đúng đơn mua và dòng hàng; đúng địa điểm và ngày | Tồn kho tăng 100 kg; giá trị tăng 5.000.000 VND |
| Ghi nhận hóa đơn | Tham chiếu đúng chứng từ; đối chiếu số lượng và giá trị | Công nợ nhà cung cấp tăng 5.000.000 VND; phần trung gian liên quan được đối trừ theo giả định |
| Thanh toán | Đúng khoản phải trả, đối tác, số tiền và điều kiện xử lý | Khoản phải trả được thanh toán; luồng ngân hàng phụ thuộc phương án thanh toán của dự án |

Bút toán khái quát tại hai sự kiện đầu có giá trị như sau:

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận hàng | Tồn kho nguyên vật liệu: 5.000.000 VND | Tài khoản trung gian nhận hàng/hóa đơn, GR/IR: 5.000.000 VND |
| Ghi nhận hóa đơn | GR/IR: 5.000.000 VND | Phải trả nhà cung cấp: 5.000.000 VND |

Theo đúng giả định, phần GR/IR của giao dịch này có phát sinh Có 5.000.000 VND và Nợ 5.000.000 VND, nên số dư ròng là 0 sau hai bước. Không thể suy ra toàn bộ tài khoản GR/IR của doanh nghiệp bằng 0 vì còn nhiều giao dịch khác.

### 8.3. Khi kết quả không khớp

Giả sử báo cáo tồn chỉ tăng 80 kg, nhưng người dùng nói đã nhận đủ 100 kg. Functional cần truy theo chứng từ:

1. Xác nhận có cùng vật tư, đơn vị tính, đơn vị tổ chức và mốc thời gian hay không.
2. Tìm chứng từ nhận hàng và số lượng thực tế đã ghi nhận cho đúng dòng đơn mua.
3. Kiểm tra các chứng từ nhận bổ sung, đảo nhận hàng hoặc trả hàng liên quan.
4. Kiểm tra bộ lọc báo cáo, loại tồn và địa điểm được hiển thị.
5. Đối chiếu chứng từ kế toán liên quan và giá trị ghi nhận, nếu nghiệp vụ có định giá.
6. Sau khi có nguyên nhân, xác định sửa dữ liệu giao dịch, dữ liệu chủ, cấu hình, quyền hay báo cáo.

Nếu hệ thống chỉ ghi nhận 80 kg với các giả định giá trên, giá trị nhận tương ứng là 4.000.000 VND. Một hóa đơn 100 kg tương đương 5.000.000 VND tạo ra chênh lệch cần xử lý. Cách hệ thống ghi nhận, chặn hoặc xử lý chênh lệch còn phụ thuộc thiết lập và điều kiện nghiệp vụ; không được mặc định rằng hệ thống luôn tự từ chối hóa đơn này.

Điểm quan trọng trong công việc functional là đưa ra chuỗi bằng chứng đủ để phân biệt “thực tế đã nhận 100 kg nhưng ghi nhận thiếu” với “chỉ nhận 80 kg nhưng hóa đơn lập cho 100 kg”. Hai nguyên nhân dẫn đến cách xử lý khác nhau.

## 9. Chuẩn bị đưa vào vận hành

### 9.1. Dữ liệu chuyển đổi và đối chiếu

Functional xác định dữ liệu cần cho quy trình, quy tắc kiểm tra, ánh xạ và tiêu chí chấp nhận. Chủ sở hữu nghiệp vụ chịu trách nhiệm xác nhận nội dung; nhóm dữ liệu thực hiện trích xuất, chuyển đổi và tải theo phân công.

Các đối chiếu cần kết hợp nhiều mức:

- Số bản ghi và trường bắt buộc để phát hiện thiếu dữ liệu.
- Quan hệ giữa các đối tượng, như vật tư với đơn vị tổ chức cần sử dụng.
- Số lượng và giá trị tồn kho theo phạm vi chuyển đổi.
- Công nợ hoặc số dư đầu kỳ theo đối tượng và tổng kiểm soát đã thống nhất.
- Mẫu giao dịch thực tế để chứng minh dữ liệu sau tải sử dụng được.

Tải thành công về kỹ thuật chưa đủ chứng minh dữ liệu đúng. Ví dụ, cùng 1.000 bản ghi vật tư nhưng đơn vị tính sai có thể làm hỏng cả mua hàng và sản xuất.

### 9.2. Cutover và quyết định sẵn sàng

Cutover là chuỗi hoạt động chuyển từ cách vận hành cũ sang hệ thống đích. Functional tham gia lập trình tự nghiệp vụ, diễn tập, kiểm tra điều kiện trước và sau từng bước, xác định ai xác nhận kết quả và thời điểm chuyển giao.

Kế hoạch cần làm rõ dữ liệu nào được chốt, giao dịch nào còn mở, cách xử lý giao dịch phát sinh trong thời gian chuyển đổi, thứ tự tải dữ liệu và điều kiện để người dùng bắt đầu làm việc. Tiêu chí quyết định vận hành phải dựa trên bằng chứng, bao gồm trạng thái lỗi quan trọng, kết quả UAT, đối chiếu dữ liệu và khả năng hỗ trợ.

Functional cung cấp đánh giá cho phần việc được giao. Quyết định đưa toàn hệ thống vào vận hành thuộc cơ chế quản trị dự án và các chủ sở hữu liên quan.

### 9.3. Đào tạo và bàn giao

Hướng dẫn cho người dùng cần thể hiện mục đích, điều kiện trước khi thực hiện, thao tác chính, kết quả cần kiểm tra và cách xử lý ngoại lệ thường gặp. Tài liệu hỗ trợ vận hành cần thêm điểm tra cứu chứng từ, thông tin cần thu thập khi báo lỗi, nhóm phụ trách và đường chuyển xử lý.

Một hướng dẫn chỉ có ảnh màn hình dễ mất giá trị khi giao diện thay đổi. Giải thích quy tắc nghiệp vụ và kết quả mong đợi giúp người dùng nhận ra sai lệch ngay cả khi vị trí nút thay đổi.

## 10. Vận hành: từ thông báo lỗi đến nguyên nhân

### 10.1. Thu thập thông tin đủ để tái hiện

Khi nhận yêu cầu “không hạch toán được”, functional nên lấy:

- Hệ thống, môi trường và thời điểm xảy ra.
- Người dùng hoặc vai trò gặp lỗi, kèm thông tin quyền cần thiết cho điều tra.
- Chứng từ, dòng chứng từ, đối tượng tổ chức và bước thực hiện.
- Thông báo đầy đủ, kết quả thực tế và kết quả mong đợi.
- Phạm vi ảnh hưởng: một giao dịch, một nhóm dữ liệu hay nhiều đơn vị.
- Thay đổi gần đây và ví dụ tương tự đang hoạt động đúng.

Thông tin phải được xử lý theo quy định truy cập của dự án; bằng chứng có thể dùng mã tham chiếu và lược bỏ dữ liệu không cần thiết.

### 10.2. Phân loại để giao đúng nhóm

| Nhóm nguyên nhân | Dấu hiệu cần điều tra | Cách phối hợp |
|---|---|---|
| Thao tác hoặc trình tự | Người dùng bỏ bước tiền điều kiện hoặc chọn sai tham chiếu | Hướng dẫn và kiểm tra lại quy trình |
| Dữ liệu giao dịch | Số lượng, ngày, đối tác hoặc tham chiếu không đúng | Chủ nghiệp vụ kiểm tra, xử lý theo quy trình sửa hoặc đảo phù hợp |
| Dữ liệu chủ | Lỗi lặp lại ở một nhóm vật tư hay đối tác có thuộc tính chung | Functional cùng chủ dữ liệu xác minh và sửa đúng phạm vi |
| Cấu hình | Quy tắc không khớp thiết kế, ảnh hưởng một phạm vi tổ chức | Kiểm tra thiết kế, thay đổi được quản lý và kiểm thử hồi quy |
| Phân quyền | Cùng nghiệp vụ, tài khoản có vai trò khác thực hiện được | Nhóm phân quyền phân tích; functional xác nhận quyền cần cho nghiệp vụ |
| Tích hợp hoặc chương trình | Sai dữ liệu qua giao diện, xử lý trùng hoặc lỗi mã | Nhóm kỹ thuật điều tra; functional cung cấp quy tắc và ca tái hiện |
| Hạ tầng hoặc nền tảng | Dịch vụ không sẵn sàng, kết nối hoặc hiệu năng có vấn đề | Nhóm vận hành kỹ thuật xử lý; functional đánh giá ảnh hưởng nghiệp vụ |

Đây là hướng điều tra ban đầu, không phải bằng chứng kết luận. Một thông báo có thể là hậu quả cuối của nhiều nguyên nhân khác nhau.

### 10.3. Đóng sự cố bằng kiểm chứng

Phân biệt biện pháp khôi phục tạm thời với sửa nguyên nhân gốc. Ví dụ, xử lý thủ công một giao dịch có thể giúp công việc tiếp tục nhưng vẫn cần sửa quy tắc khiến giao dịch sau bị lỗi.

Sau khi sửa, cần chạy lại tình huống ban đầu với dữ liệu thích hợp, kiểm tra chứng từ và số liệu liên quan, thực hiện hồi quy theo vùng ảnh hưởng và nhận xác nhận nghiệp vụ theo quy trình hỗ trợ. “Không còn thông báo lỗi” chưa đủ nếu hệ thống ghi nhận sai số tiền hoặc sai đối tượng chi phí.

## 11. Ranh giới trách nhiệm và năng lực phối hợp

Functional không cần một mình thực hiện mọi việc. Tuy vậy, người này cần theo dõi đến khi vấn đề nghiệp vụ có kết quả rõ ràng.

| Vai trò | Trách nhiệm tiêu biểu | Functional phối hợp như thế nào? |
|---|---|---|
| Chủ quy trình, key user | Xác nhận quy tắc, quyết định nghiệp vụ và nghiệm thu trong thẩm quyền | Làm rõ yêu cầu, trình phương án và cung cấp bằng chứng |
| Nhóm phát triển | Thiết kế và xây dựng phần kỹ thuật, xử lý lỗi mã | Viết đặc tả, giải thích dữ liệu và kiểm thử chức năng |
| Nhóm dữ liệu | Thực hiện các hoạt động chuyển đổi và tải dữ liệu được giao | Định nghĩa kiểm tra, ánh xạ nghiệp vụ và đối chiếu |
| Nhóm phân quyền | Thiết kế, cấp và kiểm tra quyền theo quy trình | Mô tả nhiệm vụ, phạm vi tổ chức và kiểm thử vai trò |
| Nhóm nền tảng, vận hành kỹ thuật | Quản lý môi trường và các hoạt động kỹ thuật liên quan | Cung cấp phụ thuộc, phối hợp chuyển thay đổi và đánh giá ảnh hưởng |
| Quản lý dự án, quản lý thay đổi | Điều phối tiến độ, phạm vi, nguồn lực và quyết định | Báo cáo rủi ro, phụ thuộc, mức hoàn thành và việc cần quyết định |

Phân công thực tế phải được dự án xác nhận. Không mặc định người cấu hình cũng là người được quyền duyệt yêu cầu, giải phóng chặn thanh toán hay đưa thay đổi vào vận hành.

## 12. Bài tập tự kiểm tra

### Tình huống

Doanh nghiệp trong ví dụ mua hàng phát hiện một hóa đơn 100 kg đã được ghi nhận trong khi chứng từ nhận hàng hiện chỉ có 80 kg. Người dùng yêu cầu: “Hãy sửa cấu hình để mọi hóa đơn như vậy đều không lưu được.”

Giữ nguyên đơn giá 50.000 VND/kg và các giả định không thuế, không phí phụ. Chưa có thông tin xác nhận doanh nghiệp muốn chặn ghi nhận hóa đơn hay chỉ chặn thanh toán. Chưa biết 20 kg còn lại đã được nhận ngoài thực tế hay chưa.

Hãy trả lời:

1. Cần làm rõ những dữ kiện nào trước khi thay đổi?
2. Giá trị nhận hàng và hóa đơn đang đối chiếu chênh nhau bao nhiêu?
3. Đề xuất ít nhất bốn ca kiểm thử có kết quả mong đợi, nêu rõ điểm chưa thể kết luận khi yêu cầu chưa được xác nhận.
4. Những bằng chứng nào cần thu thập để xác định nguyên nhân và nghiệm thu cách xử lý?
5. Ai cần tham gia quyết định nghiệp vụ và ai hỗ trợ thực hiện?

### Gợi ý tự đối chiếu

**Câu 1:** Cần xác nhận thực nhận, chứng từ nhận hàng và các lần đảo hoặc trả hàng; cùng dòng đơn mua và cùng đơn vị tính; quy tắc cho giao từng phần; mục tiêu chặn ghi nhận hay chặn thanh toán; ngưỡng chênh lệch và thẩm quyền xử lý ngoại lệ. Không thể kết luận phải đổi cấu hình chỉ từ mô tả ban đầu.

**Câu 2:** Giá trị nhận 80 kg là 4.000.000 VND; hóa đơn 100 kg là 5.000.000 VND; chênh 1.000.000 VND. Đây là chênh lệch theo dữ kiện hiện có, chưa chứng minh nguyên nhân là nhận thiếu ngoài thực tế hay ghi nhận thiếu trên hệ thống.

**Câu 3:** Có thể chọn ca nhận và hóa đơn cùng 100 kg; nhận 80 kg và hóa đơn 100 kg; nhận bổ sung 20 kg rồi đánh giá lại tình trạng hóa đơn; đảo một phần nhận hàng sau khi hóa đơn đã ghi nhận; người không có thẩm quyền thử giải phóng chặn. Với ca khớp, kỳ vọng đi qua luồng thường khi đủ điều kiện khác. Với ca chênh lệch, cần ngăn thanh toán tự do theo quy tắc đã duyệt; việc được lưu hóa đơn hay không và điều kiện giải phóng phải chờ quyết định thiết kế. Ca quyền cần chứng minh người không có thẩm quyền không thực hiện được hành động giải phóng.

**Câu 4:** Cần đơn mua, các chứng từ nhận hoặc đảo, hóa đơn, trạng thái xử lý, lịch sử liên quan và bút toán nếu có; kèm dữ liệu chủ, cấu hình trong phạm vi điều tra và kết quả tái hiện. Khi nghiệm thu, đối chiếu cả trạng thái kiểm soát lẫn số lượng và giá trị sau xử lý.

**Câu 5:** Mua hàng, kho và kế toán công nợ xác nhận thực tế và quy tắc. Chủ quy trình hoặc người có thẩm quyền quyết định chính sách. Functional thiết kế phương án và kiểm thử; nhóm phân quyền, kỹ thuật hoặc dữ liệu tham gia theo nguyên nhân được xác nhận.

## 13. Những dấu hiệu cho thấy một đầu việc functional đã hoàn thành

Một đầu việc đạt mức có thể bàn giao khi người tiếp nhận trả lời được các câu hỏi sau:

- Đang đáp ứng yêu cầu nào, cho quy trình và đối tượng nào?
- Quyết định thiết kế nào đã được thống nhất và ai chịu trách nhiệm?
- Cấu hình, dữ liệu hoặc phát triển nào đã thay đổi?
- Ca thành công và ngoại lệ quan trọng đã được kiểm chứng đến đâu?
- Chứng từ, trạng thái và bút toán nào chứng minh kết quả?
- Còn giới hạn, lỗi hoặc phụ thuộc nào cần theo dõi?
- Người dùng và nhóm hỗ trợ sẽ thực hiện hoặc xử lý ngoại lệ như thế nào?

Thói quen nối yêu cầu với quy tắc, dữ liệu, chứng từ và bằng chứng giúp functional làm việc nhất quán từ khảo sát đến vận hành, đồng thời xác định sai lệch giữa các phân hệ bằng dữ kiện có thể kiểm tra.