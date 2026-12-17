# Chọn Datasphere hoặc BW/4HANA theo kho dữ liệu hiện có

> Đừng chọn kho dữ liệu chỉ vì một sản phẩm mới hơn hoặc đội dự án quen công cụ hơn. Hãy bắt đầu từ nơi đang giữ lịch sử đã đối soát, logic tính chỉ tiêu và trách nhiệm vận hành; chỉ quyết định di chuyển khi chứng minh được cách giữ đúng những tài sản đó.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập bản kiểm kê kho dữ liệu SAP hiện tại, tách phần dữ liệu, biến đổi, ngữ nghĩa và quyền truy cập.
- Giải thích khi nào nên tiếp tục khai thác SAP BW/4HANA, khi nào nên xây mô hình mới trong SAP Datasphere và khi nào nên kết hợp hai nền tảng.
- Phân biệt tích hợp với kho BW/4HANA đang chạy, nhập mô hình và chuyển đổi sang SAP Datasphere, SAP BW bridge.
- Đề xuất một phép thử có thể kiểm chứng bằng chứng từ, số liệu lịch sử, độ mới dữ liệu và tài khoản nghiệp vụ.
- Viết quyết định kiến trúc có điều kiện, không đánh đồng kết nối thành công với báo cáo đã đúng.

## 1. Bối cảnh và phạm vi quyết định

Bài học đặt ở mức bản đồ phân tích SAP: chọn nơi xây và vận hành sản phẩm dữ liệu dựa trên tài sản hiện có. Đây không phải hướng dẫn cấu hình kết nối hoặc kế hoạch chuyển đổi toàn bộ hệ thống. Các tên đối tượng và số liệu doanh nghiệp phía dưới là dữ liệu minh họa, không phải SAP Business Content có sẵn.

## 2. Phân biệt sản phẩm, tài sản và nhu cầu

### 2.1. BW/4HANA và Datasphere không phải hai giao diện của cùng một kho

SAP BW/4HANA là giải pháp kho dữ liệu được tối ưu cho SAP HANA. Một hệ thống thực tế có thể chứa các tầng lưu trữ, luồng nạp, phép biến đổi và mô hình phân tích đã được doanh nghiệp vận hành nhiều năm. Vì vậy, “đang dùng BW/4HANA” chỉ là dòng đầu của bản kiểm kê; điều quan trọng hơn là những quy tắc nào đã nằm trong kho đó. [SAP Learning: Describing SAP BW/4HANA](https://learning.sap.com/courses/analytics-with-sap-solutions/describing-sap-bw-4hana_b4f2b54b-b4f4-40c7-9c6a-3e3c0f02afab).

SAP Datasphere cung cấp khả năng tích hợp, chuẩn bị và mô hình hóa dữ liệu. Việc thu nhận dữ liệu có thể bao gồm truy cập liên kết tới nguồn hoặc sao chép về kho, tùy kết nối và tính năng được hỗ trợ. Đó là lựa chọn kỹ thuật phải kiểm chứng cho từng nguồn, không phải lời hứa “mọi dữ liệu đều không cần sao chép”. [SAP Help: Acquiring, Preparing, and Modeling Data](https://help.sap.com/docs/SAP_DATASPHERE/d4f3c5a0bb074d09ae9b42b2b9bd7a08/83a5259b699e4bd4894470adf91192a7.html?locale=en-US).

Quyết định phù hợp có thể là giữ báo cáo tài chính trên BW/4HANA nhưng xây một miền phân tích mới trên Datasphere. SAP mô tả cả hướng khai thác BW/4HANA hiện hữu và hướng hybrid, trong đó Datasphere mở rộng các mô hình được cung cấp từ BW/4HANA. **Hybrid ở đây nghĩa là kết hợp hai nền tảng**, không phải tự động sao chép mọi dữ liệu sang cả hai. [SAP Help: SAP BW/4HANA for On-Premise and Hybrid Scenarios](https://help.sap.com/docs/sap-btp-guidance-framework/integration-architecture-guide/using-sap-bw-4hana).

### 2.2. Tách ba câu hỏi dễ bị trộn lẫn

| Câu hỏi | Bằng chứng cần có | Sai lầm khi bỏ qua |
|---|---|---|
| Sản phẩm dữ liệu cần phục vụ quyết định nào? | Người dùng, chỉ tiêu, chiều phân tích, chu kỳ và thời điểm chốt | Làm dashboard đẹp nhưng không phục vụ nghiệp vụ |
| Tài sản đúng hiện nằm ở đâu? | Đối tượng kho, quy tắc, lịch sử, chủ sở hữu, kết quả đối soát | Xây lại logic mà không biết bản nào là chuẩn |
| Đặt phần việc mới ở đâu? | Khả năng tích hợp, kiểm soát, vận hành và kết quả thử nghiệm | Chọn theo tên sản phẩm thay vì khả năng bàn giao |

Ví dụ, “cần xem doanh thu và chi phí giao hàng trong một báo cáo SAC” chưa đủ để chọn Datasphere. Cần biết doanh thu là hóa đơn hay bút toán doanh thu, chi phí là phát sinh hay đã phân bổ, có cần giữ lại trạng thái cuối tháng hay không và số liệu chuẩn hiện do ai ký xác nhận. SAP Analytics Cloud là nơi tiêu thụ phân tích trong tình huống này; việc dùng SAC không tự quyết định nơi phải lưu hoặc tính toàn bộ dữ liệu.

## 3. Kiểm kê kho hiện hữu trước khi so sánh

Không mở đầu bằng danh sách tính năng. Hãy chọn một sản phẩm dữ liệu đại diện rồi truy ngược tới nguồn.

### 3.1. Bảy nhóm tài sản phải nhìn thấy

| Nhóm kiểm kê | Ví dụ cần ghi rõ | Câu hỏi quyết định |
|---|---|---|
| Nguồn và cách lấy dữ liệu | Hệ thống S/4HANA, extractor hoặc CDS, khóa chứng từ, thời điểm nạp | Có đường lấy dữ liệu được hỗ trợ và có quyền sử dụng không? |
| Lịch sử và mức chi tiết | 36 kỳ đã chốt; theo dòng chứng từ hay tổng hợp theo tháng | Phần nào không còn tái dựng được từ trạng thái hiện tại của nguồn? |
| Biến đổi nghiệp vụ | Đảo dấu, quy đổi tiền tệ, ánh xạ tài khoản, phân bổ | Có đặc tả và bộ dữ liệu kiểm chứng hay chỉ có mã đang chạy? |
| Ngữ nghĩa chỉ tiêu | Doanh thu thuần, kỳ tài chính, tỷ giá, hierarchy và bộ lọc | Mô hình mới có giữ cùng ý nghĩa hay chỉ cùng tên cột? |
| Điều phối và vận hành | Chuỗi nạp, phụ thuộc, cảnh báo, xử lý nạp lại | Ai đảm bảo số liệu sẵn sàng đúng thời điểm? |
| Quyền và khả năng truy nguồn | Phạm vi company code, quyền xem chi tiết, nhật ký | Người tiêu thụ cuối thấy đúng phần được phép không? |
| Người dùng và phụ thuộc | Báo cáo đang dùng, giao diện xuống hệ khác, người ký số liệu | Thay mô hình này làm ảnh hưởng sản phẩm nào? |

Trong BW/4HANA, bản kiểm kê có thể liệt kê ADSO lưu dữ liệu, transformation xử lý dữ liệu, process chain điều phối, CompositeProvider kết hợp mô hình và query phục vụ phân tích. Không suy rằng mọi hệ thống đều dùng cùng một cấu trúc hoặc mọi đối tượng đều có thể chuyển nguyên trạng. Phải ghi tên kỹ thuật thực tế, loại đối tượng, phiên bản, quan hệ phụ thuộc và bằng chứng sử dụng.

### 3.2. Phiếu kiểm kê mẫu cho một chỉ tiêu

```text
Sản phẩm: Doanh thu thuần đã chốt theo công ty và kỳ tài chính
Người xác nhận: Chủ sở hữu báo cáo tài chính quản trị
Hạt dữ liệu cần đối soát: Công ty + năm tài chính + kỳ + tiền tệ báo cáo
Nguồn truy vết: Dòng chứng từ kế toán được đưa vào phạm vi báo cáo
Tài sản hiện có: Kho BW/4HANA và query đã được đối soát
Lịch sử phải giữ: 36 kỳ; phân biệt kỳ chưa chốt và kỳ đã chốt
Quy tắc trọng yếu: Đảo bút toán, ánh xạ tài khoản, tỷ giá, thời điểm chốt
Phụ thuộc: Báo cáo tháng và tệp bàn giao cho phòng kiểm soát
Chưa có bằng chứng: Cách phản ánh bút toán hạch toán muộn sau khóa kỳ
```

Dòng “chưa có bằng chứng” là đầu việc cần xác minh, không phải ô được phép điền bằng suy đoán. Nếu lịch sử đã lưu cách nhìn tại thời điểm chốt, truy vấn lại dữ liệu hiện tại của nguồn có thể không tái tạo được cùng kết quả. Khi đó, một mô hình mới “đọc trực tiếp” không đương nhiên thay thế được tài sản lịch sử.

## 4. Chọn giữa ba hướng kiến trúc

### 4.1. Tiếp tục dùng BW/4HANA cho phạm vi đang chạy tốt

Đây là phương án đáng đưa vào so sánh khi chỉ tiêu trọng yếu, lịch sử đã chốt và quy trình vận hành đều đang tập trung trong BW/4HANA; yêu cầu mới chủ yếu mở rộng báo cáo hiện tại; và các ràng buộc triển khai vẫn cho phép sử dụng môi trường đó.

Lập luận cần dựa trên giá trị còn sử dụng được: giữ bộ số liệu đã đối soát, giảm số quy tắc phải viết lại và bảo toàn trách nhiệm vận hành trong giai đoạn bàn giao. Không nên lập luận rằng “đã đầu tư rồi nên không được thay đổi”. Chi phí quá khứ không đủ chứng minh lợi ích tương lai; một kho thiếu người vận hành hoặc mô hình không còn phù hợp vẫn cần phương án thay thế.

**Bằng chứng tối thiểu:** danh sách tài sản sẽ tái sử dụng, người tiếp tục sở hữu chúng, mức dịch vụ đạt được và các khoảng trống mà phương án này chưa giải quyết.

### 4.2. Xây phần việc mới trong Datasphere

Phương án này đáng thử khi chưa có kho BW phù hợp cho miền đang xét, hoặc cần kết hợp thêm dữ liệu ngoài SAP mà mô hình hiện hữu chưa phục vụ; đồng thời tổ chức có định hướng và khả năng vận hành nền tảng cloud tương ứng.

Dữ liệu mới không nhất thiết đồng nghĩa với xây mọi thứ lại từ chứng từ nguồn. Có thể tái sử dụng một sản phẩm dữ liệu đã được quản trị làm đầu vào rồi xây phần mở rộng. Ngược lại, không nên tạo tầng trung gian trong BW chỉ vì BW đang tồn tại nếu tầng đó không mang lại lịch sử, quy tắc hay trách nhiệm cần thiết.

**Bằng chứng tối thiểu:** nguồn hợp lệ, hạt dữ liệu phù hợp, nơi giữ lịch sử, mô hình quyền, kiểm thử độ mới và cách đối soát với nguồn. “Dùng được SQL” hoặc “đã dựng được một view” chưa đáp ứng các yêu cầu này.

### 4.3. Hybrid: giữ lõi đã kiểm soát, mở rộng có ranh giới

Hybrid phù hợp khi cần giữ phần BW/4HANA đã ổn định nhưng bổ sung nguồn, chiều phân tích hoặc sản phẩm dữ liệu mới trong Datasphere. Hợp đồng giữa hai bên phải nói rõ:

1. Đối tượng nào được cung cấp và ai sở hữu định nghĩa của nó.
2. Độ chi tiết, khóa ghép, đơn vị, tiền tệ và trạng thái chốt.
3. Dữ liệu được đọc từ xa hay được sao chép; độ mới được đo ở đâu.
4. Quyền truy cập được áp dụng tại các điểm nào.
5. Hệ thống nào xử lý sửa sai, nạp lại và thông báo ảnh hưởng.

Nhập mô hình BW/4HANA vào Datasphere hỗ trợ tái sử dụng metadata và dữ liệu để xây hoặc mở rộng mô hình. Đây là khả năng cần đánh giá theo loại đối tượng, phiên bản nguồn và phạm vi hỗ trợ của cơ chế nhập; không phải bằng chứng rằng toàn bộ query, logic và hành vi người dùng đã tương đương. [SAP Help: Importing SAP BW/4HANA Models](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a3d4a2f91bea4810ba8839ff73577dac.html?locale=en-US).

### 4.4. BW bridge là một nhánh chuyển đổi cần thẩm định riêng

SAP Datasphere, SAP BW bridge cung cấp các khả năng BW trong public cloud, bao gồm tái sử dụng những cấu trúc, phép biến đổi và tùy biến BW thuộc phạm vi hỗ trợ. Vì vậy, khi doanh nghiệp muốn chuyển dịch tài sản BW sang cloud, phải đưa BW bridge vào đánh giá. Nhưng **kết nối một BW/4HANA đang chạy với Datasphere không đồng nghĩa với đã chuyển đổi sang BW bridge**. [SAP Help: SAP Datasphere, SAP BW Bridge](https://help.sap.com/docs/SAP_BW_BRIDGE/107a6e8a38b74ede94c833ca3b7b6f51/61f90ed7df584441908e8538f9d44b27-274.html).

Ở mức quyết định, lập danh sách đối tượng dự kiến chuyển, phụ thuộc, logic cần điều chỉnh, dữ liệu cần chuyển và cách đối chiếu sau chuyển. Không hứa “nhấc toàn bộ BW sang cloud” khi chưa kiểm tra khả năng chuyển đổi. Những lựa chọn liên quan SAP Business Data Cloud cũng cần được đối chiếu với phạm vi dịch vụ, phiên bản và thỏa thuận thực tế; không suy ra quyền sử dụng từ việc tài liệu có nhắc tên sản phẩm.

### 4.5. Luồng quyết định có điều kiện

```mermaid
flowchart TD
    A[Chốt sản phẩm dữ liệu và tiêu chí đúng] --> B[Kiểm kê kho và lịch sử hiện có]
    B --> C{Tài sản BW phù hợp và đang được kiểm soát?}
    C -->|Có| D{Yêu cầu mới nằm trong phạm vi hiện hữu?}
    D -->|Có| E[Thử tiếp tục hoặc mở rộng BW/4HANA]
    D -->|Không| F[Thử hybrid BW/4HANA và Datasphere]
    C -->|Không| G[Thử mô hình mới trong Datasphere]
    E --> H[Kiểm tra số liệu quyền độ mới và vận hành]
    F --> H
    G --> H
    H --> I{Đạt điều kiện bắt buộc?}
    I -->|Không| J[Giải quyết khoảng trống hoặc loại phương án]
    I -->|Có| K[Chốt phạm vi triển khai và chủ sở hữu]
```

Đây là luồng đề xuất để tổ chức bằng chứng, không phải quy tắc định tuyến do SAP bắt buộc. Nếu tổ chức có điều kiện triển khai đặc thù, cần thêm nhánh đánh giá thay vì ép chọn Datasphere khi BW không phù hợp.

## 5. Dùng điều kiện loại trước, chấm điểm sau

### 5.1. Các điều kiện không được bù bằng điểm số

Một phương án chưa đáp ứng ràng buộc bắt buộc phải được đánh dấu **chưa đủ điều kiện**, dù tốc độ làm mẫu tốt hơn:

- Chưa xác định được quyền lấy và sử dụng dữ liệu.
- Không giữ được lịch sử bắt buộc hoặc không thể giải thích sự khác biệt với số đã chốt.
- Không bảo vệ được phạm vi dữ liệu của người tiêu thụ cuối.
- Không có chủ sở hữu cho xử lý lỗi và nạp lại.
- Không đạt ngưỡng độ mới hoặc cửa sổ vận hành mà nghiệp vụ đã thống nhất.
- Chưa xác nhận được tính sẵn có của kết nối hoặc đối tượng cần dùng trong môi trường thực tế.

Sau khi qua điều kiện loại, mới so sánh mức tái sử dụng, công sức bổ sung, khả năng bàn giao, tải lên nguồn, dung lượng lưu và độ phức tạp vận hành. Có thể dùng điểm 1–5 để hỗ trợ thảo luận nhưng phải kèm bằng chứng và tiêu chí chấm. Không dùng trọng số đẹp để che một lỗ hổng kiểm soát.

### 5.2. Mẫu bảng đánh giá

| Tiêu chí | BW/4HANA hiện hữu | Datasphere mới | Hybrid | Bằng chứng phải đính kèm |
|---|---|---|---|---|
| Giữ số đã chốt | Đánh giá | Đánh giá | Đánh giá | Tập kỳ và tổng kiểm soát |
| Tái sử dụng logic | Đánh giá | Đánh giá | Đánh giá | Danh mục quy tắc và phần đã thử |
| Kết hợp nguồn ngoài SAP | Đánh giá | Đánh giá | Đánh giá | Khóa ghép, cách nạp và mẫu dữ liệu |
| Độ mới, tải nguồn | Đánh giá | Đánh giá | Đánh giá | Kết quả đo trong tải đại diện |
| Quyền người dùng | Đánh giá | Đánh giá | Đánh giá | Ma trận quyền và thử nghiệm âm |
| Vận hành, khôi phục | Đánh giá | Đánh giá | Đánh giá | Kịch bản lỗi, nạp lại, người chịu trách nhiệm |
| Công sức và nguồn lực | Đánh giá | Đánh giá | Đánh giá | Ước lượng từ đội thực hiện, không lấy từ tên sản phẩm |

Nếu chưa đo được thì ghi “chưa có bằng chứng”. Mục tiêu của bảng là làm lộ bất định, không phải buộc mọi ô đều có điểm.

## 6. Sản phẩm mẫu: mở rộng báo cáo chênh lệch quản trị giao hàng

### 6.1. Bối cảnh và dữ kiện

Doanh nghiệp giả định An Phát đã có BW/4HANA chứa doanh thu thuần theo company code, kỳ tài chính và đồng tiền báo cáo. Query tài chính đã được đối soát cho 36 kỳ; báo cáo tháng và một tệp bàn giao kiểm soát đang dùng kết quả này.

Bộ phận vận hành muốn bổ sung chi phí giao hàng từ hệ thống logistics để xem lợi nhuận quản trị. Phạm vi thử nghiệm được giới hạn như sau:

| Dữ kiện | Quy định của tình huống |
|---|---|
| Hạt dữ liệu dùng để ghép | Company code + năm tài chính + kỳ + đồng tiền báo cáo |
| Phạm vi | Hai company code 1000 và 2000; kỳ 2026-10 |
| Đơn vị | Triệu VND; số liệu ví dụ đã cùng đồng tiền |
| Doanh thu | Số đã chốt lấy từ sản phẩm dữ liệu BW hiện hữu |
| Chi phí logistics | Tổng hợp cùng hạt dữ liệu; loại bỏ bản ghi trùng theo khóa nghiệp vụ trước khi ghép |
| Chỉ tiêu mới | Doanh thu thuần trừ chi phí giao hàng trong phạm vi; không gọi là lợi nhuận kế toán đầy đủ |
| Độ mới yêu cầu | Bản chi phí được xác nhận sẵn sàng chậm nhất 07:00 hôm sau |
| Điều kiện bảo vệ | Không thay định nghĩa query tài chính; giữ nguyên số doanh thu đã chốt |

Các mốc trên là yêu cầu giả định của case, không phải mức dịch vụ mặc định của SAP.

Dữ liệu đã làm sạch và tổng hợp cho phép thử:

| Company code | Doanh thu từ BW | Chi phí logistics | Chênh lệch quản trị dự kiến |
|---|---:|---:|---:|
| 1000 | 12.000 | 900 | 11.100 |
| 2000 | 8.000 | 700 | 7.300 |
| Tổng | 20.000 | 1.600 | 18.400 |

### 6.2. Ba điểm phân tích quyết định

**Điểm 1: không xây lại doanh thu để giải bài toán chi phí mới.** Tài sản cần giữ là lịch sử và định nghĩa doanh thu đã được kiểm soát. Nếu viết lại doanh thu từ chứng từ nguồn trong Datasphere, dự án phải chứng minh lại logic tỷ giá, đảo bút toán, ánh xạ và thời điểm chốt trước khi có thể thay thế. Phần việc đó chưa được yêu cầu trong phạm vi thử nghiệm.

**Điểm 2: không ghép dữ liệu khác hạt.** Nếu chi phí vẫn ở mức dòng vận đơn nhưng doanh thu ở mức công ty–kỳ, ghép thẳng rồi cộng doanh thu có thể nhân số doanh thu theo số vận đơn. Phải tổng hợp chi phí về cùng hạt hoặc xây quy tắc phân bổ được nghiệp vụ phê duyệt. Case này chọn tổng hợp, không tự bịa khóa vận đơn chung giữa hai hệ thống.

**Điểm 3: một chỉ tiêu phải có một chủ sở hữu định nghĩa.** Nhóm tài chính tiếp tục chịu trách nhiệm doanh thu. Nhóm vận hành chịu trách nhiệm chi phí và trạng thái hoàn tất nguồn logistics. Mô hình mở rộng chịu trách nhiệm khóa ghép, phép trừ và nhãn “chênh lệch quản trị”. Không để cả BW lẫn Datasphere cùng duy trì hai bản định nghĩa doanh thu độc lập mà không có cơ chế kiểm soát.

### 6.3. Phương án đề xuất và điều kiện đi tiếp

Chọn **thử nghiệm hybrid**: lấy sản phẩm doanh thu được kiểm soát từ BW/4HANA, kết hợp phần chi phí trong Datasphere, sau đó cho người dùng xem kết quả qua mô hình tiêu thụ phù hợp. Đây là suy luận từ dữ kiện case, không phải khuyến nghị áp dụng cho mọi doanh nghiệp.

Phải kiểm chứng đường cung cấp mô hình thực tế trước khi chốt thiết kế. Nếu cơ chế tái sử dụng dự kiến không hỗ trợ đối tượng đang có, cần đánh giá một đường tích hợp được hỗ trợ khác hoặc thay đổi phạm vi. Không được coi một sơ đồ kiến trúc là bằng chứng kết nối đã hoạt động.

**Phiếu quyết định bàn giao của case:**

| Trường quyết định | Nội dung được chốt cho thử nghiệm |
|---|---|
| Phương án và trạng thái | Hybrid; chỉ được triển khai thử sau khi xác nhận đường tích hợp hỗ trợ mô hình BW đang có |
| Phần giữ tại BW/4HANA | Doanh thu thuần, lịch sử 36 kỳ và query tài chính hiện hữu; tài chính sở hữu định nghĩa |
| Phần mở rộng tại Datasphere | Chi phí logistics đã loại trùng, tổng hợp về công ty–năm–kỳ–tiền tệ rồi ghép với doanh thu; vận hành xác nhận chi phí |
| Đầu ra cần bàn giao | Bảng 1000: 12.000 − 900 = 11.100; 2000: 8.000 − 700 = 7.300; tổng 18.400 triệu VND, kèm kỳ và trạng thái phiên bản |
| Quyền và độ mới | Chỉ tính tổng trong phạm vi công ty được cấp; kiểm chứng dữ liệu chi phí sẵn sàng trước 07:00 hôm sau theo thỏa thuận thử nghiệm |
| Cổng chấp nhận | Qua toàn bộ phép thử ở mục 6.5; tài chính xác nhận doanh thu, vận hành xác nhận chi phí, chủ sở hữu sản phẩm chấp nhận kết quả ghép |
| Ngoài phạm vi và điều kiện xem xét lại | Không viết lại doanh thu và không thay query tài chính; đánh giá lại nếu đường cung cấp không hỗ trợ hoặc không đạt độ mới/quyền yêu cầu |

Phiếu này là sản phẩm phân tích hoàn chỉnh cho tình huống giả định, không phải xác nhận khả năng kỹ thuật hoặc quyền sử dụng trên một tenant thực tế.

### 6.4. Ngoại lệ: chi phí đến muộn sau khi đã chốt

Ngày 03/11, logistics bổ sung 50 triệu VND chi phí của company code 1000 cho kỳ 2026-10. Doanh thu đã chốt vẫn là 12.000; chi phí kỳ tăng từ 900 lên 950 và chênh lệch quản trị thay đổi từ 11.100 xuống 11.050. Tổng chênh lệch của hai công ty giảm từ 18.400 xuống 18.350.

Trước khi công bố lại, phải có quy tắc nghiệp vụ: cho phép cập nhật báo cáo quản trị đang mở, hay giữ bản chốt và phát hành một bản điều chỉnh. Hai lựa chọn đều phải giữ được nguồn gốc khoản bổ sung và phiên bản kết quả. Không tự thay số đã được người dùng ký xác nhận mà không thể giải thích. Nếu yêu cầu lưu lại cả hai trạng thái, chỉ truy vấn trạng thái chi phí hiện tại sẽ không đủ; thiết kế phải có cách lưu hoặc tái dựng phiên bản.

### 6.5. Bộ kiểm chứng tối thiểu cho thử nghiệm

| Kiểm chứng | Cách thử | Kết quả mong đợi |
|---|---|---|
| Doanh thu không bị nhân | Đối chiếu từng công ty và tổng trước/sau ghép | 12.000; 8.000; tổng 20.000 |
| Phạm vi tiền tệ rõ | Đưa một dòng khác tiền tệ vào tập thử | Không cộng thẳng vào triệu VND; bị chặn hoặc xử lý theo quy tắc đã thống nhất |
| Chi phí không lặp | Gửi lại cùng khóa nghiệp vụ logistics | Không tăng chi phí lần thứ hai |
| Độ mới | Theo dõi thời điểm nguồn hoàn tất, nạp xong và mô hình sẵn sàng | Phân biệt được nguồn trễ với mô hình trễ; đáp ứng 07:00 theo điều kiện thử |
| Quyền xem | Người A chỉ được xem 1000; người B chỉ được xem 2000 | Không nhìn thấy số liệu công ty ngoài quyền, kể cả chi tiết và tổng |
| Điều chỉnh muộn | Bổ sung khoản 50 nêu trên | Số mới và trạng thái phiên bản đúng chính sách; có dấu vết giải thích |
| Nạp lại | Chạy lại tập dữ liệu logistics đã xử lý | Kết quả cuối không thay đổi ngoài điều chỉnh hợp lệ |

Đây là tiêu chí nghiệm thu đề xuất cho case, không phải báo cáo rằng đã chạy thử trên hệ thống SAP thật.

## 7. Kiểm tra ngữ nghĩa, quyền và vận hành ở ranh giới hai kho

### 7.1. Giữ ý nghĩa chứ không chỉ giữ số tổng

Hai mô hình có cùng tổng doanh thu vẫn có thể khác nhau ở hierarchy, xử lý giá trị chưa gán, thời điểm chọn tỷ giá hoặc phép tính chỉ tiêu không cộng được. Hãy kiểm tra ở ít nhất ba mức: tổng kiểm soát, nhóm nghiệp vụ và mẫu chứng từ. Khi có chênh lệch, phân loại trước khi sửa:

- **Phạm vi:** khác công ty, khoảng thời gian, loại chứng từ hoặc trạng thái.
- **Thời điểm:** một phía đã có điều chỉnh mới, phía kia chưa nạp.
- **Ngữ nghĩa:** khác dấu, tiền tệ, kỳ tài chính, quy tắc tổng hợp hoặc ánh xạ.
- **Kỹ thuật:** trùng khóa, mất bản ghi, lỗi chuyển kiểu hoặc nạp thiếu.
- **Quyền:** cùng truy vấn nhưng tài khoản thấy tập dữ liệu khác nhau.

Không “vá cho khớp tổng” bằng cách loại các dòng chênh lệch mà chưa giải thích nguyên nhân.

### 7.2. Quyền ở nguồn không được coi là kết quả kiểm thử ở đích

Datasphere có cơ chế data access control để lọc dữ liệu theo quyền ở mức dòng. Thiết kế còn phải phân biệt quyền của người xây mô hình trong space với quyền của người tiêu thụ bên ngoài. Hãy thử đúng đường chia sẻ và công cụ tiêu thụ dự kiến, không chỉ dùng tài khoản quản trị để mở data preview. [SAP Help: Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/a032e51c730147c7a1fcac125b4cfe14.html?locale=en-US&state=PRODUCTION&version=cloud).

Trong hồ sơ quyết định, ghi riêng danh tính truy cập nguồn, quyền trên mô hình được cung cấp và quyền người dùng cuối. Không đưa ra kết luận chung rằng quyền BW luôn được giữ nguyên hoặc luôn bị mất: phải kiểm tra cơ chế tích hợp và cách áp dụng quyền đang dùng.

### 7.3. Tính cả ngày hệ thống có lỗi

Với hybrid, cần một người chịu trách nhiệm đầu-cuối dù có nhiều đội vận hành. Bản ghi bàn giao phải chỉ rõ:

- Cách phân biệt số liệu đầy đủ với kết quả tạm thời khi một nguồn chưa xong.
- Mốc quan sát độ mới tại từng chặng, không chỉ thời điểm story được mở.
- Người nhận cảnh báo và người quyết định công bố lại dữ liệu.
- Điểm bắt đầu nạp lại, phạm vi ảnh hưởng và cách kiểm tra không nhân đôi.
- Cách báo cho người dùng rằng số liệu đang bị chậm hoặc đã được điều chỉnh.

Chi phí phương án không chỉ là phí sử dụng nền tảng. Khi lập ước lượng nội bộ, cần tính công sức kiểm chứng lại logic, vận hành hai chặng, lưu dữ liệu, chuyển dữ liệu và đào tạo đội tiếp nhận. Không gán một phương án là “rẻ hơn” nếu chưa có khối lượng và báo giá hợp lệ cho tình huống cụ thể.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chọn Datasphere chỉ vì nền tảng mới hơn | Lịch sử và logic đã kiểm soát bị viết lại ngoài phạm vi | Kiểm kê tài sản và chọn một lát cắt để chứng minh lợi ích |
| Giữ BW/4HANA chỉ vì đội quen công cụ | Yêu cầu mới bị ép vào mô hình không phù hợp | So sánh trên sản phẩm dữ liệu và điều kiện vận hành cụ thể |
| Đồng nhất nhập mô hình với hoàn thành chuyển đổi | Ngữ nghĩa, quyền hoặc xử lý ngoại lệ chưa được kiểm chứng | Lập danh mục phần tái sử dụng, phần chưa hỗ trợ và bộ đối soát |
| Ghép dữ liệu khác hạt rồi cộng toàn bộ | Số tổng bị nhân hoặc mất phân bổ | Xác nhận khóa và hạt dữ liệu trước khi thiết kế phép ghép |
| Thấy kết nối thành công nên kết luận đủ độ mới | Nguồn hoàn tất muộn hoặc chặng sao chép chưa xong | Đo thời gian đầu-cuối và phân biệt từng chặng |
| Dùng tài khoản quản trị để nghiệm thu quyền nghiệp vụ | Bỏ sót lộ dữ liệu hoặc chặn nhầm người tiêu thụ | Thử tài khoản đại diện, cả trường hợp được xem và bị từ chối |
| Ghi đè số cũ khi có điều chỉnh muộn | Mất khả năng giải thích báo cáo đã phát hành | Quy định phiên bản, kỳ chốt và quy trình công bố lại |

## Bài thực hành

Các bài dưới đây dùng dữ kiện trong case An Phát; không cần tenant SAP để hoàn thành phần phân tích. Nếu có tenant, chỉ triển khai phép thử sau khi được cấp quyền và xác nhận môi trường thử nghiệm.

1. **Phát hiện lỗi khác hạt:** company code 1000 có doanh thu 12.000 và ba dòng chi phí logistics lần lượt 300, 250, 350, cùng kỳ và đơn vị triệu VND. Giả sử ghép doanh thu với cả ba dòng rồi cộng. Tính doanh thu sai, chi phí đúng và chênh lệch sai. Đề xuất cách ra kết quả đúng mà không tự chia đều doanh thu.
2. **Xử lý chi phí đến muộn:** bản đã công bố có doanh thu/chi phí lần lượt là 12.000/900 cho 1000 và 8.000/700 cho 2000, triệu VND. Sau chốt, nhận thêm 50 chi phí của 1000 trong cùng kỳ, không thay doanh thu. Viết hai chính sách công bố hợp lệ, tính kết quả từng công ty và tổng mới, nêu thông tin phải giữ để giải thích thay đổi.
3. **Thiết kế thử nghiệm quyền:** kết quả chênh lệch quản trị cơ sở là 11.100 cho 1000 và 7.300 cho 2000, triệu VND. Có người dùng chỉ được xem 1000, chỉ được xem 2000 và không có phạm vi nào. Lập ít nhất bốn phép thử ở đường tiêu thụ báo cáo, bao gồm một phép kiểm tra tổng và một phép thử bị từ chối.
4. **Viết quyết định kiến trúc:** kho BW/4HANA đã đối soát 36 kỳ, đang phục vụ query doanh thu và báo cáo tháng; nhu cầu mới chỉ bổ sung chi phí logistics vào chỉ tiêu quản trị. Đề xuất BW/4HANA, Datasphere mới hoặc hybrid. Nêu ba tài sản cần giữ, hai điều kiện khiến đề xuất phải xem xét lại và một việc rõ ràng không thuộc phạm vi.

## Câu hỏi tự kiểm tra

1. Vì sao kho BW/4HANA hiện hữu là một tài sản cần kiểm kê chứ không tự động là lựa chọn tốt nhất?
2. Khác biệt giữa hybrid với BW/4HANA đang chạy và chuyển đổi tài sản sang BW bridge là gì?
3. Vì sao tổng doanh thu hai bên bằng nhau chưa đủ kết luận mô hình mới tương đương?
4. Hãy nêu ba bằng chứng còn thiếu nếu một nhóm chỉ báo cáo “đã kết nối Datasphere với nguồn và mở được view”.
5. Trong case, vì sao nên gọi 18.400 là chênh lệch quản trị trong phạm vi thay vì lợi nhuận kế toán đầy đủ?

## Đáp án gợi ý

<details>
<summary>Mở gợi ý cho bài thực hành</summary>

**Bài 1.** Doanh thu sai bằng 12.000 × 3 = 36.000; chi phí bằng 300 + 250 + 350 = 900; chênh lệch sai bằng 35.100. Tổng hợp chi phí về công ty–năm–kỳ–tiền tệ trước khi ghép thì doanh thu còn 12.000 và chênh lệch đúng là 11.100. Không phân bổ doanh thu theo ba dòng nếu chưa có quy tắc nghiệp vụ.

**Bài 2.** Có thể cập nhật bản quản trị còn mở và công bố lại kèm thời điểm, hoặc giữ bản chốt 18.400 rồi phát hành bản điều chỉnh 18.350. Phải giữ khóa nghiệp vụ khoản bổ sung, kỳ chịu chi phí, company code, thời điểm tiếp nhận, phiên bản dữ liệu, lý do và người xác nhận. Doanh thu không đổi; chi phí 1000 là 950 và chênh lệch 1000 là 11.050; chênh lệch 2000 vẫn 7.300. Tổng mới 18.350 giúp giải thích riêng ảnh hưởng 50, không thay âm thầm bản đã chốt.

**Bài 3.** Tối thiểu: người A thấy 1000 và tổng 11.100; người A không xem được 2000 qua lọc hoặc truy xuống; người B chỉ thấy 2000 với tổng 7.300; người không có phạm vi không thấy dữ liệu cả ở chi tiết lẫn tổng. Bổ sung thử xuất dữ liệu hoặc công cụ tiêu thụ khác nếu nằm trong phạm vi. Tổng phải tính trên tập dữ liệu được phép chứ không rò tổng toàn doanh nghiệp.

**Bài 4.** Hybrid là đề xuất phù hợp với dữ kiện hiện có: giữ lịch sử 36 kỳ, định nghĩa doanh thu và các báo cáo phụ thuộc trong BW; thêm chi phí và chỉ tiêu mở rộng trong Datasphere. Xem xét lại nếu đường cung cấp mô hình không đáp ứng phạm vi đối tượng thực tế hoặc nếu đội vận hành không thể đảm bảo độ mới đầu-cuối. Một việc ngoài phạm vi là viết lại toàn bộ doanh thu từ chứng từ nguồn. Có thể chọn phương án khác nếu đưa được bằng chứng mới và vẫn thỏa mọi điều kiện bắt buộc.

</details>

<details>
<summary>Mở gợi ý cho câu hỏi tự kiểm tra</summary>

**Câu 1.** Kho có thể chứa lịch sử, quy tắc và phụ thuộc quý giá nhưng vẫn có khoảng trống về nguồn mới, năng lực vận hành hoặc định hướng triển khai. Quyết định cần bằng chứng sử dụng tương lai, không chỉ chi phí quá khứ.

**Câu 2.** Hybrid giữ hai nền tảng cùng tham gia cung cấp sản phẩm dữ liệu với ranh giới tích hợp rõ. BW bridge là một nhánh tái sử dụng hoặc chuyển dịch những khả năng và tài sản BW thuộc phạm vi hỗ trợ sang môi trường tương ứng trong Datasphere; không tự xảy ra khi tạo kết nối.

**Câu 3.** Tổng bằng nhau có thể che sai phân bổ, bộ lọc, hierarchy, tiền tệ, cách xử lý bản ghi chưa gán và quyền. Cần thêm đối soát theo nhóm và mẫu chứng từ cùng thời điểm.

**Câu 4.** Ví dụ: bằng chứng đối soát số liệu và ngữ nghĩa; bằng chứng độ mới dưới tải đại diện; bằng chứng quyền của người tiêu thụ cuối; hoặc kịch bản nạp lại và khôi phục. Chỉ cần nêu ba nhóm cùng phép thử cụ thể.

**Câu 5.** Công thức chỉ trừ chi phí giao hàng khỏi doanh thu thuần, chưa bao gồm mọi khoản chi phí và quy tắc ghi nhận cần thiết cho lợi nhuận kế toán. Nhãn hẹp tránh làm người dùng suy diễn vượt phạm vi.

</details>

## Checklist nghiệm thu lựa chọn

- [ ] Đã nêu sản phẩm dữ liệu, người sử dụng và người ký xác nhận.
- [ ] Đã kiểm kê lịch sử, logic, ngữ nghĩa và các sản phẩm phụ thuộc trong kho hiện hữu.
- [ ] Đã phân biệt giữ BW/4HANA, xây mới, hybrid và nhánh BW bridge.
- [ ] Đã ghi phiên bản và phạm vi hỗ trợ cần kiểm tra, không hứa chuyển nguyên trạng.
- [ ] Đã xác định hạt dữ liệu, khóa ghép, đơn vị và tiền tệ.
- [ ] Đã xác định nguồn chuẩn cho từng chỉ tiêu và trách nhiệm sửa sai.
- [ ] Đã có điều kiện loại trước khi chấm điểm phương án.
- [ ] Đã thử số tổng, nhóm nghiệp vụ và chứng từ đại diện ở cùng mốc dữ liệu.
- [ ] Đã thử quyền ở đường tiêu thụ thật, không chỉ bằng tài khoản quản trị.
- [ ] Đã có quy tắc lịch sử, điều chỉnh muộn, nạp lại và công bố lại.
- [ ] Đã kiểm chứng độ mới đầu-cuối và chủ sở hữu vận hành.
- [ ] Đã ghi rõ phần chưa xác minh và điều kiện được phép triển khai tiếp.

## Tài liệu tham khảo

Tra cứu tài liệu chính thức ngày 17/12/2026. Khi áp dụng cho dự án, chọn đúng phiên bản tài liệu và kiểm tra phạm vi chức năng, kết nối, điều khoản sử dụng thực tế.

1. [SAP Learning: Describing SAP BW/4HANA](https://learning.sap.com/courses/analytics-with-sap-solutions/describing-sap-bw-4hana_b4f2b54b-b4f4-40c7-9c6a-3e3c0f02afab) — vị trí của BW/4HANA trong kho dữ liệu.
2. [SAP Help: Acquiring, Preparing, and Modeling Data](https://help.sap.com/docs/SAP_DATASPHERE/d4f3c5a0bb074d09ae9b42b2b9bd7a08/83a5259b699e4bd4894470adf91192a7.html?locale=en-US) — các khả năng tích hợp và mô hình hóa Datasphere.
3. [SAP Help: SAP BW/4HANA for On-Premise and Hybrid Scenarios](https://help.sap.com/docs/sap-btp-guidance-framework/integration-architecture-guide/using-sap-bw-4hana) — hướng kết hợp với tài sản BW hiện hữu.
4. [SAP Help: Importing SAP BW/4HANA Models](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a3d4a2f91bea4810ba8839ff73577dac.html?locale=en-US) — tái sử dụng mô hình thay vì mặc định viết lại thủ công.
5. [SAP Help: SAP Datasphere, SAP BW Bridge](https://help.sap.com/docs/SAP_BW_BRIDGE/107a6e8a38b74ede94c833ca3b7b6f51/61f90ed7df584441908e8538f9d44b27-274.html) — khả năng BW trong public cloud và hướng tái sử dụng đầu tư.
6. [SAP Help: Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/a032e51c730147c7a1fcac125b4cfe14.html?locale=en-US&state=PRODUCTION&version=cloud) — thiết kế và kiểm thử quyền ở mức dòng.
