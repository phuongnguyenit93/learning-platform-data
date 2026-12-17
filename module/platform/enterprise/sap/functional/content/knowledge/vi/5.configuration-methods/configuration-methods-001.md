# Tách yêu cầu nghiệp vụ thành tham số cấu hình và phụ thuộc dữ liệu

## Mục tiêu học tập

Yêu cầu “SAP phải kiểm soát hóa đơn vượt giá”, “chi phí phải về đúng bộ phận” hoặc “đơn bán phải dùng đúng tài khoản” đều chứa nhiều quyết định chưa được nói ra. Nếu chuyển ngay một câu như vậy thành một mã giao dịch cấu hình, người tư vấn có thể sửa đúng một tham số nhưng bỏ sót dữ liệu chủ, thông tin chứng từ hoặc điểm bàn giao khiến hành vi cuối vẫn sai.

SAP Functional cần phân rã mục tiêu nghiệp vụ thành quy tắc rõ, xác định phần nào là cấu hình và phần nào phụ thuộc dữ liệu, tổ chức, quyền, workflow hoặc tích hợp. Sau đó kiểm chứng kết quả từ chứng từ tới lượng, giá trị và bút toán trong các phạm vi FI, CO, MM, SD, PP và logistics liên quan.

Sau bài học, bạn có thể:

- Viết lại một yêu cầu thành điều kiện, hành vi và kết quả đo được.
- Tách tham số cấu hình khỏi dữ liệu chủ, dữ liệu giao dịch và điều kiện môi trường.
- Xây ma trận phụ thuộc và trình tự chuẩn bị hợp lý.
- Chọn phép thử giúp phân biệt cấu hình sai với dữ liệu hoặc cách sử dụng sai.
- Ghi quyết định, điểm chưa xác minh và bằng chứng để người khác có thể kiểm tra.

Bài trình bày phương pháp phân tích. Tên cấu hình, khóa dung sai, công cụ duy trì và chi tiết hành vi phải được xác minh theo SAP ECC hoặc SAP S/4HANA, release và edition thực tế. Các số liệu và mã trong ví dụ là dữ liệu học tập.

## 1. Từ mục tiêu tới hành vi hệ thống

### 1.1. Một yêu cầu thường chứa nhiều lớp

Ví dụ:

> Không được thanh toán hóa đơn mua cao hơn giá đã duyệt.

Cần tách các câu hỏi:

- Hóa đơn nào: tham chiếu đơn mua, mua dịch vụ, mua tồn kho hay ghi trực tiếp G/L?
- Giá nào là cơ sở: giá trên đơn mua, hợp đồng hay một nguồn khác?
- “Cao hơn” là bất kỳ chênh lệch nào hay có dung sai?
- So theo đơn giá, giá trị dòng, tổng hóa đơn hay kết hợp?
- “Không được thanh toán” có cho ghi nhận công nợ nhưng chặn tiền, hay phải từ chối ghi hóa đơn?
- Ai xử lý chênh lệch và điều kiện nào cho phép đi tiếp?
- Quy tắc áp dụng company code, đối tượng và thời điểm nào?
- Chứng từ và bút toán sau khi bị chặn phải như thế nào?

Nếu chưa trả lời, dòng “cấu hình dung sai hóa đơn” chưa phải thiết kế đáp ứng yêu cầu.

### 1.2. Mẫu phát biểu quy tắc

Có thể dùng cấu trúc:

```text
Trong [phạm vi], với [dữ kiện và trạng thái đầu vào],
khi [sự kiện] xảy ra,
hệ thống hoặc vai trò [trách nhiệm] phải [hành vi],
để đạt [kết quả nghiệp vụ].
Đạt khi [điều kiện quan sát được và bằng chứng].
```

Cần giữ hành vi cụ thể. “Cảnh báo”, “không cho lưu”, “ghi sổ nhưng chặn thanh toán” và “gửi phê duyệt” là những kết quả khác nhau. Không dùng chung từ “chặn” cho tất cả rồi để người cấu hình tự đoán.

### 1.3. Bằng chứng trước khi kết luận khoảng thiếu

Trình diễn quy trình chuẩn với dữ kiện đại diện, kiểm tra mức phù hợp rồi thu thông tin cấu hình và điều chỉnh cần thiết. Đây là cách tạo cơ sở cho quyết định thay vì lấy thao tác cũ làm đặc tả mặc định cho hệ thống mới. [SAP Learning — Conducting Fit-to-Standard Workshops](https://learning.sap.com/courses/exploring-core-sap-cloud-implementation-tasks/conducting-fit-to-standard-workshops_c435a654-085d-4c77-b61f-c3970f3b9453).

Nếu chưa biết sản phẩm có hỗ trợ điều kiện mong muốn không, ghi đây là điểm cần xác minh. Không chuyển một giả định thành cam kết “chỉ cần cấu hình” khi chưa có bằng chứng.

## 2. Phân loại thành phần giải pháp

| Thành phần | Bản chất | Ví dụ | Cách kiểm chứng |
|---|---|---|---|
| Cấu hình nghiệp vụ | Quy tắc/lựa chọn dùng năng lực chuẩn do sản phẩm hỗ trợ | Dung sai, quy tắc xác định tài khoản, điều kiện workflow | Đọc lại cấu hình đúng phạm vi và chạy ca hành vi |
| Quan hệ tổ chức | Các đơn vị và quan hệ cho phép quy trình vận hành | Purchasing organization phục vụ plant nào | Kiểm tra ma trận gán và giao dịch hợp lệ/không hợp lệ |
| Dữ liệu chủ | Thông tin dùng lại cho giao dịch | BP/supplier, vật tư, tài khoản, cost center, BOM | Đọc đúng đối tượng/cấp tổ chức/hiệu lực và thử sử dụng |
| Dữ liệu giao dịch | Giá trị và tham chiếu của lần nghiệp vụ cụ thể | Lượng, giá, đơn vị, ngày, plant, account assignment | Đối chiếu trên từng chứng từ và quan hệ trước/sau |
| Quyền và trách nhiệm | Ai được làm gì và ai chịu trách nhiệm | Người sửa đơn, người duyệt, người gỡ chặn | Thử bằng tài khoản/vai trò đại diện và quy trình thực tế |
| Công việc vận hành | Trình tự, thời điểm và cách bàn giao | Kho ghi nhận hàng, kế toán xử lý chênh lệch | Tình huống có người nhận, thời hạn và bằng chứng |
| Xử lý nền/tích hợp | Chuyển trạng thái hoặc dữ liệu giữa bước/hệ thống | Job kiểm tra lại, giao diện phân phối | Log, trạng thái nguồn/đích và kiểm tra không trùng |
| Mở rộng | Năng lực bổ sung vượt phần cấu hình đáp ứng | Logic riêng hoặc ứng dụng tích hợp | Khoảng thiếu được chứng minh; kiểm thử đầu vào/đầu ra và lỗi |
| Tiêu chí nghiệm thu | Điều kiện dùng để đánh giá kết quả | Đúng tài khoản, trạng thái, đối tác và giá trị | Kịch bản, kết quả thực tế và bằng chứng liên kết |

Có thể một yêu cầu cần tất cả các nhóm. Không gắn cả yêu cầu vào một nhãn “customizing” rồi bỏ trách nhiệm dữ liệu và vận hành.

Dữ liệu master và cấu hình có thể được duy trì trong các ứng dụng trông tương tự nhau. Cần phân loại theo ý nghĩa và vòng đời thay đổi, không chỉ theo nút Save hoặc việc thao tác trên Fiori/GUI.

## 3. Xây cây quyết định từ quy tắc nghiệp vụ

Với mỗi hành vi mong muốn, lần lượt xác định:

1. **Sự kiện kích hoạt:** tạo đơn, ghi nhận nhận hàng, ghi sổ hóa đơn, phát hành hay thanh toán.
2. **Đối tượng:** chứng từ, dòng, đối tác, vật tư hoặc đối tượng chi phí nào.
3. **Phạm vi:** company code, plant, purchasing organization, sales area, controlling area hay hệ thống nào.
4. **Dữ kiện quyết định:** số lượng, giá, đơn vị, giá trị, ngày, trạng thái, nhóm dữ liệu hoặc tài khoản nào.
5. **Nguồn dữ kiện:** cấu hình, master, chứng từ hiện tại, chứng từ trước hay hệ thống ngoài.
6. **Hành vi:** tính toán, đề xuất, kiểm tra, ghi nhận, chặn hoặc phân công.
7. **Ngoại lệ:** dữ liệu thiếu, sai, hết hiệu lực, thay đổi sau duyệt, trả hàng hoặc đảo.
8. **Bằng chứng:** trường, trạng thái, chứng từ và bút toán nào chứng minh đúng.

Một phụ thuộc không chỉ là thứ “phải tạo trước”. Nó còn có thể quyết định hành vi khác nhau. Ví dụ, cùng cấu hình dung sai nhưng một đơn có giá ước tính, một đơn có giá chắc chắn, hoặc một hóa đơn có đơn vị tính giá khác có thể đi qua logic khác. Cần xác định nhánh nghiệp vụ trước khi so kết quả.

## 4. Phụ thuộc dữ liệu phải được mô tả theo khóa, phạm vi và thời điểm

### 4.1. Không ghi chung “dữ liệu đã có”

Một phụ thuộc nên được viết đủ:

```text
Đối tượng: supplier SUP2001, liên kết BP theo mô hình đích.
Phạm vi cần dùng: company code VN01 và purchasing organization P100.
Điều kiện: đúng dữ liệu mua/kế toán và không có trạng thái chặn ngoài ca.
Người chuẩn bị/xác nhận: chủ dữ liệu đối tác, mua hàng và FI theo phần.
Bằng chứng: đọc lại từng phần dữ liệu và giao dịch mẫu.
```

Tương tự, “vật tư R sẵn sàng” cần plant, đơn vị, view mua/định giá và trạng thái liên quan. Không chỉ có mã và mô tả.

### 4.2. Ngày hiệu lực và dữ liệu sao chép

Dữ liệu chủ và điều kiện có thể có hiệu lực theo ngày. Chứng từ đã tạo có thể giữ dữ liệu được sao chép hoặc xác định tại thời điểm trước. Vì vậy, sửa master không tự bảo đảm chứng từ đang mở dùng giá trị mới.

Cần ghi:

- Ngày hoặc sự kiện dùng để xác định dữ liệu.
- Chứng từ nào đã có giá trị cũ.
- Giá trị có được cập nhật lại hay phải có xử lý riêng.
- Cách kiểm tra ca trước và sau thay đổi.

Đây là lý do cùng một cấu hình và cùng mã vật tư vẫn có thể cho kết quả khác giữa hai chứng từ nếu trạng thái hoặc dữ liệu nguồn khác nhau.

### 4.3. Dữ liệu trên chứng từ là bằng chứng quyết định

Master hiện tại giúp giải thích nguồn, nhưng khi phân tích giao dịch đã ghi nhận phải đọc trường thực tế trên chứng từ. Ví dụ, giá đơn mua đã được thay đổi, tỷ lệ quy đổi đã được giữ lại hoặc account assignment đã được nhập khác đề xuất.

Không dùng ảnh master mới chụp để kết luận một hóa đơn cũ chắc chắn dùng cùng giá trị ấy.

## 5. Ma trận phân rã yêu cầu

Một cấu trúc hữu ích là mỗi dòng tương ứng một quy tắc hoặc một kết quả cần kiểm chứng.

| Mã | Quy tắc/hành vi | Thành phần cấu hình | Phụ thuộc dữ liệu | Bằng chứng và người phụ trách |
|---|---|---|---|---|
| R-01 | Đơn mua hợp lệ cho plant | Quan hệ tổ chức và kiểm soát chứng từ liên quan | Supplier, vật tư, plant, company code và tổ chức mua | Đơn tạo đúng phạm vi; MM/chủ tổ chức |
| R-02 | Hóa đơn vượt giá theo ngưỡng bị chặn thanh toán | Cơ chế dung sai đúng loại chênh lệch/phạm vi | Đơn mua, lượng nhận, giá/đơn vị hóa đơn, trạng thái liên quan | Lý do chặn, bút toán và kết quả xử lý tiếp; MM/FI |
| R-03 | Chi phí về đúng bộ phận | Tài khoản/category, quy tắc gán và kiểm soát trường khi áp dụng | Cost center/order có hiệu lực và dữ liệu trên dòng | Dòng kế toán/CO; FI/CO và nguồn giao dịch |
| R-04 | Người đúng trách nhiệm xử lý ngoại lệ | Quyền, workflow hoặc tổ chức công việc đã chọn | Người dùng, vai trò, dữ liệu xác định người nhận | Tác vụ, quyền và kết quả; chủ quy trình/nhóm quyền |
| R-05 | Báo cáo đối chiếu không cộng trùng | Nguồn và quy tắc báo cáo | Ngày chốt, tiền tệ, ledger và tập chứng từ | Tổng về đúng nguồn; FI/CO/người báo cáo |

Cột “cấu hình” không phải nơi liệt kê mọi dữ liệu. Ví dụ, cost center cụ thể thường là dữ liệu chủ, dù sự bắt buộc phải có một đối tượng nhận có thể được ảnh hưởng bởi cấu hình và kiểm tra nghiệp vụ.

## 6. Ví dụ đầy đủ: kiểm soát chênh lệch giá hóa đơn mua

### 6.1. Yêu cầu đã được làm rõ

Doanh nghiệp giả lập muốn áp dụng cho hóa đơn mua tồn kho có tham chiếu đơn mua trong company code VN01:

- So giá hóa đơn với giá đơn mua cho đúng lượng được lập hóa đơn và đơn vị tương đương.
- Giá đơn mua không được đánh dấu là ước tính trong các ca này.
- Chênh lệch tăng **trên 2%** phải khiến hóa đơn sau khi ghi sổ bị chặn thanh toán vì lý do giá.
- Chênh lệch tăng **bằng hoặc dưới 2%** không bị chặn do quy tắc giá này.
- Vẫn cho ghi nhận hóa đơn và công nợ nếu các kiểm tra khác đều đáp ứng; yêu cầu không phải từ chối ghi sổ.
- Chỉ được giải phóng để thanh toán theo quy trình xử lý chênh lệch và quyền đã chốt.
- Các nguyên nhân chặn khác cần được phân biệt, không suy “không chặn vì giá” thành “đủ điều kiện thanh toán trong mọi hoàn cảnh”.

Đây là quyết định nghiệp vụ của ca học tập. Cần xác minh cơ chế dung sai chuẩn của hệ thống đích có đáp ứng đúng cách tính, ranh giới và phạm vi này. SAP mô tả kiểm tra chênh lệch trong Logistics Invoice Verification và trường hợp vượt ngưỡng trên có thể ghi sổ nhưng bị chặn thanh toán, khác với từ chối ghi sổ. [SAP Help — Invoice with Variances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/4270b6531de6b64ce10000000a174cb4.html).

### 6.2. Tham số cấu hình cần phân tích

| Nội dung | Quyết định hoặc việc xác minh |
|---|---|
| Phạm vi | Đúng company code VN01 và loại xử lý hóa đơn mua tham chiếu đơn |
| Loại chênh lệch | Giá, không lẫn lượng, order price quantity hoặc loại khác |
| Key/cơ chế | Xác minh key phù hợp, thường liên quan PP trong Logistics Invoice Verification cho giá thông thường |
| Giới hạn trên theo phần trăm | Cơ chế check và giá trị tương ứng yêu cầu 2% |
| Giới hạn tuyệt đối | Cần chốt có kiểm tra hay không; không để giá trị cũ vô tình đổi logic |
| Giới hạn dưới và các key khác | Không thay ngoài chủ đích; ghi tác động liên quan tới ca |
| Hành vi | Ghi sổ nhưng chặn thanh toán do vượt giá, cùng thông báo/lý do được mong đợi |
| Xử lý sau chặn | Người, quyền, điều kiện giải phóng và bước kiểm tra tiếp |

Trong ví dụ, để tách một quy tắc, giả định thiết kế chọn kiểm tra ngưỡng tăng theo phần trăm cho loại giá đang xét và không dùng ngưỡng tuyệt đối làm yếu tố chi phối ca. Cần đọc tài liệu của key và kiểm thử để xác nhận tổ hợp thiết lập thực sự có hành vi mong muốn; không suy logic kết hợp chỉ từ tên cột.

SAP nêu dung sai cho nhiều loại chênh lệch với các giới hạn và hành vi khác nhau. Các giới hạn được cấu hình còn quyết định thời điểm chặn, nên không thể gọi mọi lỗi hóa đơn là “sai dung sai giá”. [SAP Help — Setting Tolerances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/8770b6531de6b64ce10000000a174cb4.html).

### 6.3. Phụ thuộc dữ liệu và trạng thái

| Loại | Dữ kiện phải chuẩn bị |
|---|---|
| Tổ chức | VN01, plant HN01 và tổ chức mua P100 có quan hệ phù hợp |
| Supplier/BP | Đúng supplier, dữ liệu mua P100, kế toán VN01 và tài khoản đối chiếu phù hợp |
| Vật tư | Vật tư tồn kho R, đơn vị CAI, dữ liệu mua và định giá tại phạm vi liên quan |
| Giá và định giá | Đơn mua 100.000 VND/cái; giá chuẩn S 100.000 VND/cái trong ca; price basis 1 cái |
| Tài khoản | Tồn, GR/IR, chênh lệch giá và phải trả có master/cấu hình đúng |
| Đơn mua | 100 cái, giá không ước tính, đúng tiền tệ và tham chiếu |
| Nhận hàng | Nhận đủ 100 cái trước hóa đơn, không đảo hoặc có chứng từ khác ảnh hưởng |
| Hóa đơn | Đúng lượng 100 cái, đơn vị và giá theo từng ca; cân đối dữ liệu nhập |
| Vai trò | Người tạo hóa đơn và người xử lý chặn có quyền đại diện phù hợp |
| Môi trường | Kỳ ghi sổ và dữ kiện thử sẵn sàng; không có lỗi kỹ thuật hoặc phụ thuộc chưa xử lý |

Giả định không có thuế, phụ phí, chiết khấu, tỷ giá, chênh lệch lượng, thanh toán, xuất dùng hoặc các nguyên nhân chặn khác trong những ca kiểm thử này. Nếu phần thực tế có các yếu tố đó, phải bổ sung dữ kiện và phép kiểm, không dùng giả định đơn giản để tuyên bố bao phủ mọi hóa đơn.

### 6.4. Tính trước dữ kiện ranh giới

Giá trị tham chiếu cho 100 cái là:

```text
100 × 100.000 = 10.000.000 VND
Chênh lệch % = (Giá trị hóa đơn tương đương − Giá trị tham chiếu)
               / Giá trị tham chiếu × 100
```

Dùng các ca độc lập với đơn/nhận hàng và hóa đơn tương ứng riêng để tránh cộng dồn lượng đã lập hóa đơn:

| Ca | Giá hóa đơn/cái | Giá trị hóa đơn | Chênh lệch tăng | Tỷ lệ | Kết quả do quy tắc giá |
|---|---:|---:|---:|---:|---|
| T0 | 100.000 | 10.000.000 | 0 | 0% | Không chặn do giá |
| T1 | 101.900 | 10.190.000 | 190.000 | 1,9% | Không chặn do giá |
| T2 | 102.000 | 10.200.000 | 200.000 | 2,0% | Không chặn do giá theo yêu cầu |
| T3 | 102.100 | 10.210.000 | 210.000 | 2,1% | Chặn thanh toán do giá |

“Trên 2%” là ranh giới phải được chứng minh. Nếu hệ thống thực tế cho kết quả khác ở T2, cần phân tích logic, làm tròn và thiết lập; không tự đổi yêu cầu thành “từ 2%” để hợp thức hóa.

### 6.5. Bút toán của ca T3 không biến mất vì hóa đơn bị chặn thanh toán

Với dữ kiện giá chuẩn bằng giá đơn mua, nhận hàng ghi khái niệm:

```text
Nợ tồn kho       10.000.000
Có GR/IR         10.000.000 VND
```

Với hóa đơn T3 giá trị 10.210.000 VND và mô hình giá chuẩn của ca, bút toán khái niệm:

```text
Nợ GR/IR                 10.000.000
Nợ chênh lệch giá           210.000
Có supplier/phải trả     10.210.000 VND
```

Các tài khoản cụ thể phải khớp thiết kế đã được xác nhận. Dòng supplier và cập nhật tài khoản đối chiếu là hai cách đọc quan hệ sổ phụ–sổ cái của cùng ghi nhận, không phải hai khoản phải trả riêng.

T3 đạt khi hóa đơn được ghi đúng công nợ và bị chặn thanh toán vì lý do giá theo yêu cầu. Không yêu cầu phải trả bằng không chỉ vì bị chặn. Tồn của ca vẫn có 100 cái trị giá 10.000.000 VND theo giả định giá chuẩn; chênh lệch 210.000 không được bỏ qua khi đối chiếu giá trị hóa đơn.

Các cách hạch toán giá trị khác có thể xuất hiện với mô hình định giá khác. Nếu đổi price control, tồn hoặc nghiệp vụ, phải xác định lại kết quả kỳ vọng; không dùng nguyên bút toán này cho mọi hệ thống.

### 6.6. Kiểm chứng bước sau chặn

Cần xác minh công nợ và lý do chặn được bước xử lý thanh toán liên quan tôn trọng theo thiết kế, không chỉ nhìn một cờ trên màn hình. Nếu dùng kiểm tra lựa chọn thanh toán, cần chuẩn bị đúng hạn, phương thức, phạm vi và các điều kiện khác để kết luận không bị nhiễu.

Việc giải phóng sau xử lý chênh lệch cũng cần phép kiểm riêng: ai được làm, điều kiện nào đã giải quyết và kết quả ra sao. Không tự cho rằng job hoặc người dùng sẽ gỡ chặn chỉ vì giá trên master vừa được đổi.

## 7. Ma trận phụ thuộc của ví dụ

| Thành phần | Phụ thuộc trước | Người phụ trách | Bằng chứng sẵn sàng |
|---|---|---|---|
| Quy tắc giá 2% | Yêu cầu, ranh giới, phạm vi và hành vi đã chốt | Chủ quy trình mua/FI | Định nghĩa và ca ranh giới được thống nhất |
| Cấu hình dung sai | Nền tảng đích và tài liệu key phù hợp | MM cùng FI | Đọc lại key/phạm vi/limits và giải thích logic |
| Dữ liệu supplier | Tổ chức và tài khoản liên quan | Chủ đối tác, mua và FI | Dữ liệu mua/kế toán đúng, liên kết mã rõ |
| Dữ liệu vật tư | Plant, định giá, tài khoản và đơn vị | Chủ vật tư, MM/FI | Giá, price unit, valuation class và đơn vị đúng |
| Chứng từ đầu vào | Master và quan hệ tổ chức sẵn sàng | Người mua/kho | Đơn và nhận hàng có lượng/giá/tham chiếu đúng |
| Hóa đơn thử | Đầu vào đúng từng ca, dữ liệu không cộng dồn | Người kiểm thử/FI | T0–T3 có đối tượng riêng và giá trị đúng |
| Xử lý chặn | Quyền, trách nhiệm, điều kiện và công cụ | Chủ quy trình/nhóm quyền | Tài khoản đại diện thực hiện đúng phạm vi |
| Đối chiếu | Nguồn chứng từ, ngày, ledger/tiền tệ nếu áp dụng | FI/CO và kiểm thử | Tập chứng từ, bút toán và trạng thái có thể truy lại |

Ma trận làm rõ công việc nào có thể làm song song về mặt tổ chức và công việc nào phụ thuộc kết quả trước. Không thể nghiệm thu T3 nếu chưa có đúng giá đơn và giá hóa đơn, dù cấu hình đã được lưu.

## 8. Phân rã các yêu cầu khác theo cùng phương pháp

### 8.1. “Chi phí phải về đúng cost center”

Cần tách:

- Bản chất chi phí và tài khoản/category theo nền tảng.
- Trường hợp cần cost center hay order/WBS/đối tượng khác.
- Quy tắc đề xuất, bắt buộc hoặc kiểm tra đối tượng.
- Dữ liệu cost center có company code, controlling area, hiệu lực và quan hệ phù hợp.
- Giá trị thực tế trên dòng chứng từ và tác động CO.

Một cost center mặc định giúp bút toán lưu được nhưng sai trách nhiệm chưa đáp ứng yêu cầu. Ngược lại, field status bắt buộc không tự bảo đảm người dùng nhập đúng bộ phận.

### 8.2. “Nhập hàng phải vào đúng tài khoản tồn”

Cần tách loại nghiệp vụ, material type, valuation class, phạm vi định giá, chart, transaction key, modifier/rule theo cơ chế sử dụng và master của tài khoản đích. Đồng thời kiểm tra lượng, đơn vị và giá trị định giá.

Không coi valuation class là số tài khoản hoặc yếu tố duy nhất. Không đổi class sang một giá trị đã có cấu hình chỉ để hết thông báo mà bỏ bản chất kế toán.

### 8.3. “Doanh thu phải theo nhóm sản phẩm”

Cần xác định yêu cầu muốn tài khoản doanh thu khác nhau, một chiều phân tích sản phẩm hay cả hai. Cấu hình xác định tài khoản SD khác với việc báo cáo theo material/product group.

Dữ liệu cần có có thể gồm account assignment group liên quan của vật tư/đối tác, account key và dữ liệu trên billing theo quy tắc. Phải xem chứng từ đã giữ giá trị nào và kết quả chuyển kế toán, không chỉ master hiện tại.

### 8.4. “Sản xuất phải tự xuất đủ linh kiện”

Cần xác định phương thức xuất, thời điểm, điều kiện tự động hóa và phạm vi nguyên vật liệu. Dữ liệu phụ thuộc gồm BOM, đơn vị/quy đổi, lệnh, thành phần, plant/kho, trạng thái và lượng thực tế. Costing cần nguồn hoạt động/chi phí phù hợp.

Một chỉ báo tự động không chứng minh mọi thành phần đã được ghi nhận thành công. Cần kiểm tra lỗi xử lý, chứng từ vật tư, lượng tiêu dùng và đối tượng chi phí.

### 8.5. “Kho chỉ giao hàng được phép”

Cần xác định “được phép” theo tình trạng đơn, loại tồn, chất lượng, picking, quyền hay điều kiện khác. Những điều này có thể được xử lý ở ERP, giải pháp kho hoặc điểm tích hợp.

Cấu hình ở một ứng dụng chưa đủ nếu kênh khác vẫn cho đi tiếp ngoài chủ đích. Phải xác định phạm vi kênh và sự kiện được kiểm soát, cùng trạng thái nguồn/đích.

## 9. Chuyển phân rã thành trình tự thực hiện

### Bước 1 — Chốt yêu cầu có ranh giới

Ghi kết quả, phạm vi, đơn vị, tiền tệ, thời điểm và ngoại lệ. Tách điều chắc chắn khỏi giả định. Các từ “đúng”, “nhanh”, “tự động” phải được chuyển thành điều có thể quan sát.

### Bước 2 — Xác minh năng lực chuẩn

Dùng tài liệu đúng phiên bản và trình diễn với dữ kiện đại diện. Xác định phần đã đáp ứng và phần chưa rõ. Không hứa cấu hình hay mở rộng trước khi biết khoảng thiếu.

### Bước 3 — Lập ma trận cấu hình và dữ liệu

Với mỗi quy tắc, ghi tham số và phạm vi cấu hình, đối tượng master, dữ liệu chứng từ, người và điều kiện môi trường. Đặt mã liên kết giữa yêu cầu, quyết định và phép thử.

### Bước 4 — Chuẩn bị theo phụ thuộc

Thường cần nền tảng/tổ chức và cấu hình nền trước, sau đó master, chứng từ và kịch bản. Thứ tự thật phụ thuộc đối tượng; phải xác định cụ thể, không sử dụng một thứ tự cứng cho mọi dự án.

Cách chuyển cấu hình và cách nạp hoặc phân phối master có thể khác nhau. Không giả định transport một request sẽ mang đủ đối tác, vật tư, giá và dữ liệu giao dịch thử sang môi trường khác.

### Bước 5 — Thực hiện và đọc lại

Sau thay đổi cấu hình, kiểm tra đúng môi trường, phạm vi và giá trị. Sau chuẩn bị dữ liệu, mở đúng cấp tổ chức/hiệu lực. Sau tạo chứng từ, đọc trường thực tế đã được hệ thống xác định.

### Bước 6 — Kiểm thử có kiểm soát

Giữ những dữ kiện ngoài yếu tố đang thử ổn định khi mục tiêu là phân biệt nguyên nhân. Sau khi chứng minh từng quy tắc, kiểm thử chuỗi liên quan để đảm bảo chúng phối hợp đúng.

Các biến thể làm thay đổi lượng, giá, đối tượng và trạng thái cần dữ kiện riêng; không cộng dồn ca độc lập hoặc để một ca sửa dữ liệu phá tiền đề ca sau.

### Bước 7 — Ghi kết luận đúng mức bằng chứng

Phân biệt cấu hình đã lưu, chức năng đã chạy, tích hợp đã đúng và yêu cầu đã có đủ bằng chứng. Nếu dữ liệu hoặc môi trường thiếu, đánh giá ca bị chặn thay vì ghi đạt hay đổi kết quả kỳ vọng.

## 10. Khoanh vùng khi kết quả không đúng

| Quan sát | Cần kiểm tra trước | Kết luận chưa được phép |
|---|---|---|
| Tất cả ca vượt giá đều không bị chặn | Đúng phạm vi/key, check limit, giá thực tế, cơ sở tính và đường nhập hóa đơn | “SAP không hỗ trợ” ngay lập tức |
| Chỉ một supplier có hành vi khác | Thuộc tính, giá/chứng từ và các nguyên nhân chặn riêng | “Cấu hình chung chắc chắn sai” |
| Ca 2% và 2,1% giống nhau | Dữ kiện, đơn vị/price basis, làm tròn và logic key | Đổi yêu cầu ranh giới để khớp kết quả |
| Hóa đơn bị chặn nhưng không có công nợ | Đã post, park hay còn draft; lỗi ghi sổ khác | Coi mọi trạng thái “blocked” là cùng hành vi |
| Tiền đúng nhưng tài khoản sai | Master phân loại và tổ hợp xác định tài khoản | Sửa giá để bút toán tổng hợp nhìn đúng |
| Tài khoản đúng nhưng cost center sai | Dữ liệu dòng, hiệu lực và nguồn default/derivation | Bỏ yêu cầu quản trị vì bút toán đã cân |
| DEV đúng, TEST sai | Phiên bản cấu hình, dữ liệu, quyền, ngày và các phụ thuộc môi trường | Mặc định chỉ do transport |
| Sửa master xong ca cũ vẫn sai | Dữ liệu đã sao chép, trạng thái và cơ chế cập nhật chứng từ | Sửa master lần nữa không có phân tích |

Một thay đổi chỉ nên được chọn sau khi tìm được điểm lệch và hiểu tác động. Nếu chưa tái hiện được, ghi rõ điều kiện chưa biết và thu thêm bằng chứng; không dùng thử nhiều tham số trong cùng một lần rồi không biết cái nào tạo kết quả.

## 11. Tiêu chí của một bản phân rã tốt

Bản thiết kế sẵn sàng thực hiện khi người khác có thể:

1. Hiểu kết quả nghiệp vụ và ranh giới áp dụng.
2. Tìm được quy tắc cùng tham số cấu hình dự kiến hoặc điểm còn phải xác minh.
3. Biết đối tượng master, cấp tổ chức, hiệu lực và trạng thái cần có.
4. Chuẩn bị đúng chứng từ và dữ kiện thử.
5. Xác định trách nhiệm, quyền và điểm bàn giao.
6. Tính được lượng, giá trị và trạng thái mong đợi theo giả định đã chốt.
7. Đối chiếu từ nguồn tới bút toán và báo cáo mà không suy diễn từ một thông báo thành công.
8. Phân biệt chưa đáp ứng, chưa được thử và thiếu điều kiện để thử.

Mức chi tiết phải đủ để tái hiện, không phải liệt kê mọi bảng kỹ thuật. Đường cấu hình hữu ích khi nó gắn với quyết định và bằng chứng; một danh sách transaction code riêng lẻ không thay được nội dung đó.

## 12. Bài tập tự đối chiếu

### Đề bài

Một quản lý nói:

> Mọi hóa đơn mua vượt giá 5% phải bị chặn; chi phí phải về đúng bộ phận và người mua phải nhận được thông báo.

Nhóm triển khai lập đúng một đầu việc: “Cấu hình 5% trong dung sai”. Hãy chỉ ra những phần còn thiếu để có thể thiết kế và nghiệm thu.

Sau đó xét một ca độc lập đã được chốt: hóa đơn cho 50 cái, giá đơn mua 200.000 VND/cái, giá hóa đơn 212.000 VND/cái, cùng đơn vị, VND, không có thuế/phụ phí/chiết khấu hoặc chênh lệch lượng. Quy tắc học tập là ghi sổ nhưng chặn thanh toán nếu tăng trên 5%. Tính cơ sở, phần chênh lệch và tỷ lệ; nêu kết quả cần kiểm chứng về trạng thái.

### Tự đối chiếu

Những phần còn thiếu gồm:

- Phạm vi company code, loại hóa đơn và quy trình áp dụng.
- Cơ sở giá, cách tính và ranh giới “trên” hay “từ” 5%, cùng ngưỡng tuyệt đối nếu có.
- “Chặn” là chặn ghi sổ hay chặn thanh toán; nếu vẫn ghi công nợ thì bút toán mong đợi ra sao.
- Dữ liệu supplier, vật tư, tổ chức, đơn vị, price basis và chứng từ tham chiếu.
- Nhận hàng, hóa đơn từng phần và các nguyên nhân chặn khác có trong phạm vi nào.
- Bản chất chi phí và đối tượng nhận; mua tồn kho không mặc định ghi chi phí cost center ngay.
- Quy tắc xác định “đúng bộ phận”, hiệu lực và dữ liệu nguồn.
- Người mua được xác định từ đâu, kênh thông báo nào, khi nào gửi và xử lý lỗi thế nào.
- Quyền và trách nhiệm xử lý/gỡ chặn cùng phép kiểm bước thanh toán.
- Dữ kiện dưới, bằng và trên ngưỡng, kết quả mong đợi và bằng chứng.

Với ca số liệu: cơ sở 50 × 200.000 = **10.000.000 VND**; hóa đơn 50 × 212.000 = **10.600.000 VND**; tăng **600.000 VND**, tương đương **6%**. Theo yêu cầu đã chốt, hóa đơn vẫn được ghi sổ nếu các kiểm tra khác đạt và phải bị chặn thanh toán do giá. Chỉ có số phần trăm chưa đủ xác định toàn bộ bút toán định giá vì ca chưa cung cấp mô hình giá tồn; cần bổ sung nếu tiêu chí bao gồm các dòng đó.

Tách yêu cầu thành cấu hình và phụ thuộc dữ liệu giúp functional biến mục tiêu thành công việc có thể thực hiện và kiểm tra. Kết quả đáng tin phải nối được quy tắc, tham số, dữ liệu nguồn, chứng từ và bút toán, để giải pháp hoạt động đúng trong cả bước riêng lẫn quy trình liên phân hệ.